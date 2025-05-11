# Refactoring Plan

##. **General Plan**

- **Incremental Refactor:** Move one class/module at a time, run tests after each step.
- **Update Imports:** Refactor all imports to match the new structure.
- **Documentation:** Update `README.md` and any architecture docs to reflect the new structure.

## **Current Structure Observations**

- **Monolithic Files:** Many files (e.g., `module.py`, `registers.py`, `state.py`) contain multiple classes, some of which are large and unrelated.
- **Mixing Sync/Async:** Some modules (e.g., DALI) mix synchronous and asynchronous logic in the same files.
- **Module/Channel Patterns:** There is a clear pattern of "module" and "channel" classes, but sometimes multiple types are in one file.
- **Base vs. Concrete:** Base classes and concrete implementations are sometimes in the same file.
- **Naming:** File and class names are generally clear and descriptive.

---

## **Proposed Refactoring Plan**

### **A. Move Classes to Their Own Files**

- Each major class (especially base classes and concrete implementations) should have its own file, unless they are tightly coupled.
- Example: `WagoModule` → `wago_module.py`, `Wg750DaliMaster` → `wg750_dali_master.py`, etc.

### **B. Separate Async and Sync Logic**

- For modules supporting both sync and async (e.g., DALI), split into `dali_channel.py` (sync) and `async_dali_channel.py` (async).
- If async logic is only a small part, consider an `async_` subpackage or suffix.

### **C. Group Related Classes**

- Keep tightly related classes (e.g., a base and its direct subclass) together if splitting would harm readability.
- Otherwise, prefer one-class-per-file.

### **D. Directory Structure**

- Consider subfolders for:
  - `modules/analog/`, `modules/digital/`, etc. (already present, but ensure consistency)
  - `modules/dali/async/` for async-specific code if it grows.

### **E. Typing and Documentation**

- Ensure all public APIs are type-annotated.
- Add or update docstrings as needed.

### **F. Test Structure**

- Mirror the new structure in the `tests/` directory for easier test discovery and maintenance.

---

## **Additional Suggestions**

- **Abstract Base Classes:** Move all ABCs to a `base/` or `abstract/` subpackage for clarity.
- **Utilities/Helpers:** Move utility functions (not classes) to a `utils.py` or `helpers.py` if not already present.
- **Constants:** Centralize constants in a `const.py` or similar.
- **Configuration:** Ensure all config/data classes are in a `config.py` or `settings.py`.
- **Avoid Circular Imports:** Refactoring may introduce circular dependencies; watch for this and use local imports or refactor dependencies as needed.
- **Async/Await Consistency:** If async is used, ensure all I/O and dependent code is consistently async.
