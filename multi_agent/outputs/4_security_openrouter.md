# Security Audit Checklist

## `leave_bp.py`

| Check | Status | Details |
|-------|--------|---------|
| **SQL Injection** | **PASS** | All queries use parameterized `?` placeholders via `cur.execute("...", (params,))`. No string interpolation. |
| **Hardcoded Secrets** | **PASS** | No API keys, passwords, or tokens in source. |
| **Missing RBAC** | **FAIL** | `admin_required` / `student_required` decorators call `login_required(f)` incorrectly – they return the *decorator function* instead of invoking it. Unauthenticated users bypass RBAC and hit `current_user.is_admin` (AttributeError) or proceed. |
| **Weak Validation** | **PARTIAL** | • `reason` only presence-checked (no length/sanitization).<br>• `from_date`/`to_date` parsed but `datetime.now().date()` fallback uses `dir()` hack – unreliable.<br>• Overlap query uses string dates (`from_date_str`) vs parsed `date` objects – works only if DB stores ISO strings. |
| **Other Issues** | **NOTE** | `get_db()` imports `app.db` at runtime (circular-import risk). `conn.close()` in every path but no context manager – leak on early `return`. |

---

## `mess_bp.py`

| Check | Status | Details |
|-------|--------|---------|
| **SQL Injection** | **PASS** | All queries parameterized. |
| **Hardcoded Secrets** | **PASS** | None found. |
| **Missing RBAC** | **FAIL** | Same decorator bug as `leave_bp.py`: `return login_required(f)` returns a function, not a response. `/admin/*` routes exposed. |
| **Weak Validation** | **PARTIAL** | • `day`/`meal` whitelisted ✅.<br>• `menu_items` only `.strip()` – no length limit, XSS risk if rendered raw.<br>• `rating` validated 1–5 ✅.<br>• `review`/`date` unvalidated – `date` used directly in SQL (format mismatch risk). |
| **Other Issues** | **NOTE** | `ON CONFLICT` syntax is SQLite-specific (ok if only SQLite). `rate_menu` trusts `menu_id` from URL – no ownership check (student can rate any menu). |

---

## Summary

| File | Critical Findings |
|------|-------------------|
| `leave_bp.py` | **RBAC bypass** (decorator bug), date-handling fragility |
| `mess_bp.py`  | **RBAC bypass** (same bug), missing menu-item length/XSS guard, `menu_id` authorization gap |

**Overall: FAIL** – Fix decorator logic (`return login_required(f)(*args, **kwargs)` or `return f(*args, **kwargs)` after manual check) before deploying.