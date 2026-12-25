from __future__ import annotations

import hashlib
import importlib.util
import marshal
import shutil
import sys
import types
from pathlib import Path

from hermes_sdk import Plugin

from plugin import acceptance, runtime


PLUGIN_DIR = Path(__file__).resolve().parents[1] / "plugin"


def _evict_package(module_name: str) -> None:
    for name in list(sys.modules):
        if name == module_name or name.startswith(module_name + "."):
            sys.modules.pop(name, None)
    parent, _, child = module_name.rpartition(".")
    parent_module = sys.modules.get(parent) if parent else None
    if parent_module is not None and hasattr(parent_module, child):
        delattr(parent_module, child)


def _load_package_as(plugin_dir: Path, module_name: str):
    parent, _, child = module_name.rpartition(".")
    if parent and parent not in sys.modules:
        namespace = types.ModuleType(parent)
        namespace.__path__ = []
        namespace.__package__ = parent
        sys.modules[parent] = namespace
    _evict_package(module_name)
    spec = importlib.util.spec_from_file_location(
        module_name,
        plugin_dir / "__init__.py",
        submodule_search_locations=[str(plugin_dir)],
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    if parent:
        setattr(sys.modules[parent], child, module)
    try:
        spec.loader.exec_module(module)
    except BaseException:
        _evict_package(module_name)
        raise
    return module


def _assert_verified(provenance: dict, expected_prefix: str) -> None:
    assert provenance["identityStatus"] == "verified"
    assert provenance["identityReason"] is None
    assert provenance["buildFingerprint"].startswith("sha256:")
    assert len(provenance["buildFingerprint"]) == len("sha256:") + 64
    assert provenance["fingerprintScheme"] == "loaded-module-code-objects-v2"
    assert provenance["modules"]
    assert all(name == expected_prefix or name.startswith(expected_prefix + ".")
               for name in provenance["modules"])
    assert len(provenance["moduleIdentities"]) == 7
    assert all(row["codeFingerprint"].startswith("sha256:")
               for row in provenance["moduleIdentities"])


def test_directory_entrypoint_exports_the_sdk_declaration() -> None:
    namespace = "hermes_plugins.pi_specialist_root_probe"
    module = _load_package_as(PLUGIN_DIR.parent, namespace)
    try:
        assert isinstance(module.plugin, Plugin)
        assert "register" not in vars(module)
        assert {item.name for item in module.plugin.tools} == {
            "pi_specialist_list", "pi_specialist_submit", "pi_specialist_status", "pi_specialist_result",
            "pi_specialist_cancel", "pi_specialist_usage", "pi_specialist_handoff", "pi_specialist_cleanup",
        }
    finally:
        _evict_package(namespace)


def test_standalone_plugin_namespace_has_import_pinned_identity() -> None:
    assert runtime.__package__ == "plugin"
    provenance = runtime.runtime_provenance()
    _assert_verified(provenance, "plugin")
    assert provenance["runtimeInstanceId"]
    assert provenance["loadedAtNs"] > 0
    assert provenance["identityEstablishedAtNs"] >= provenance["loadedAtNs"]
    assert set(acceptance.REVIEW_STATES) == {"PASS", "FAIL", "NEEDS-INFO"}


def test_hermes_directory_plugin_namespace_resolves_real_loaded_modules() -> None:
    # The serving loader currently exposes the plugin package beneath this namespace.
    namespace = "hermes_plugins.pi_specialist_bridge.plugin"
    module = _load_package_as(PLUGIN_DIR, namespace)
    try:
        provenance = module.runtime.runtime_provenance()
        _assert_verified(provenance, namespace)
        assert provenance["buildFingerprint"] == runtime.runtime_provenance()["buildFingerprint"]
        assert provenance["modules"] == [
            namespace,
            namespace + ".runtime",
            namespace + ".protocol",
            namespace + ".security",
            namespace + ".transport",
            namespace + ".acceptance",
            namespace + ".event_inbox",
        ]
        assert module.TOOLSET == "pi_specialist"
        assert module.MUTATING_TOOLS == frozenset({
            "pi_specialist_submit", "pi_specialist_handoff", "pi_specialist_cancel"
        })
        assert module.TOOL_SCHEMA_FINGERPRINT.startswith("sha256:")
        assert len(module.TOOL_SCHEMA_FINGERPRINT) == len("sha256:") + 64
        declared = {item.name: item.schema for item in module.plugin.tools}
        local = {item.name: item.schema for item in sys.modules["plugin"].plugin.tools}
        assert declared == local
    finally:
        _evict_package(namespace)


def test_returned_provenance_cannot_mutate_the_pinned_identity() -> None:
    provenance = runtime.runtime_provenance()
    fingerprint = provenance["buildFingerprint"]
    provenance["buildFingerprint"] = "sha256:" + "0" * 64
    provenance["moduleIdentities"][0]["codeFingerprint"] = "sha256:" + "0" * 64
    current = runtime.runtime_provenance()
    assert current["identityStatus"] == "verified"
    assert current["buildFingerprint"] == fingerprint


def test_tool_schema_and_permission_constants_are_part_of_identity() -> None:
    package = sys.modules["plugin"]
    original_schema_fingerprint = package.TOOL_SCHEMA_FINGERPRINT
    original_mutating = package.MUTATING_TOOLS
    original_fingerprint = runtime.runtime_provenance()["buildFingerprint"]
    package.TOOL_SCHEMA_FINGERPRINT = "sha256:" + "0" * 64
    package.MUTATING_TOOLS = original_mutating | frozenset({"pi_specialist_unapproved_test"})
    try:
        changed = runtime.runtime_provenance()
        assert changed["identityStatus"] == "unverified"
        assert changed["identityReason"] == "loaded_code_changed_since_identity_snapshot"
        assert changed["buildFingerprint"] is None
    finally:
        package.TOOL_SCHEMA_FINGERPRINT = original_schema_fingerprint
        package.MUTATING_TOOLS = original_mutating
    restored = runtime.runtime_provenance()
    assert restored["identityStatus"] == "verified"
    assert restored["buildFingerprint"] == original_fingerprint


def test_missing_required_loaded_module_is_explicitly_unverified() -> None:
    package = runtime.__package__
    missing_name = package + ".protocol"
    removed = sys.modules.pop(missing_name)
    try:
        provenance = runtime.runtime_provenance()
        assert provenance["identityStatus"] == "unverified"
        assert provenance["identityReason"] == "required_module_missing_or_replaced"
        assert provenance["buildFingerprint"] is None
        assert missing_name in provenance["missingModules"]
    finally:
        sys.modules[missing_name] = removed
    _assert_verified(runtime.runtime_provenance(), package)


def test_loaded_identity_ignores_disk_edits_but_fresh_import_observes_them(tmp_path: Path) -> None:
    staged_plugin = tmp_path / "plugin"
    shutil.copytree(PLUGIN_DIR, staged_plugin)
    namespace = "hermes_plugins.pi_specialist_identity_probe"
    first_module = _load_package_as(staged_plugin, namespace)
    first = first_module.runtime.runtime_provenance()
    _assert_verified(first, namespace)

    runtime_file = staged_plugin / "runtime.py"
    original_file_digest = hashlib.sha256(runtime_file.read_bytes()).hexdigest()
    runtime_file.write_text(
        runtime_file.read_text(encoding="utf-8")
        + "\n\ndef _fresh_import_identity_marker():\n    return 'new loaded implementation'\n",
        encoding="utf-8",
    )
    assert hashlib.sha256(runtime_file.read_bytes()).hexdigest() != original_file_digest

    still_loaded = first_module.runtime.runtime_provenance()
    assert still_loaded["identityStatus"] == "verified"
    assert still_loaded["buildFingerprint"] == first["buildFingerprint"]

    _evict_package(namespace)
    fresh_module = _load_package_as(staged_plugin, namespace)
    try:
        fresh = fresh_module.runtime.runtime_provenance()
        _assert_verified(fresh, namespace)
        assert fresh["buildFingerprint"] != first["buildFingerprint"]
        assert fresh["identityEstablishedAtNs"] > first["identityEstablishedAtNs"]
    finally:
        _evict_package(namespace)


def test_code_fingerprint_falls_back_when_optional_code_fields_are_missing() -> None:
    class LegacyCode:
        def __init__(self, code: types.CodeType) -> None:
            self.code = code

        def __getattr__(self, name: str):
            if name in {"co_qualname", "co_exceptiontable"}:
                raise AttributeError(name)
            return getattr(self.code, name)

    code = compile("def fingerprint_target():\n    return 7\n", "<legacy-python>", "exec").co_consts[0]
    payload = runtime._code_fingerprint_payload(LegacyCode(code))

    assert payload["qualname"] == code.co_name
    assert payload["exceptiontable"] == ""


def test_in_memory_code_replacement_revokes_certification_until_restored() -> None:
    original = acceptance.parse_semantic_review.__code__
    original_digest = marshal.dumps(original)
    original_provenance = runtime.runtime_provenance()
    replacement = compile(
        "def replacement(output, child_report):\n    return {'status': 'MISSING'}\n",
        "<synthetic-loaded-code-change>",
        "exec",
    ).co_consts[0]
    acceptance.parse_semantic_review.__code__ = replacement
    try:
        changed = runtime.runtime_provenance()
        assert changed["identityStatus"] == "unverified"
        assert changed["identityReason"] == "loaded_code_changed_since_identity_snapshot"
        assert changed["buildFingerprint"] is None
    finally:
        acceptance.parse_semantic_review.__code__ = original

    restored = runtime.runtime_provenance()
    assert marshal.dumps(acceptance.parse_semantic_review.__code__) == original_digest
    assert restored["identityStatus"] == "verified"
    assert restored["buildFingerprint"] == original_provenance["buildFingerprint"]
