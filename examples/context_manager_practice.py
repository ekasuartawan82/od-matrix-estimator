"""
Context Manager Practice Exercises
===================================

Complete these exercises BEFORE implementing UnitOfWork.
This 15-minute investment will save hours of debugging!

Run this file: python examples/context_manager_practice.py
"""

print("=" * 70)
print("CONTEXT MANAGER PRACTICE EXERCISES")
print("=" * 70)


# =============================================================================
# EXERCISE 1: Basic Logger Context Manager
# =============================================================================

print("\n" + "=" * 70)
print("EXERCISE 1: Basic Context Manager")
print("=" * 70)


class SimpleLogger:
    """Basic context manager that logs entry and exit."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        print(f"[{self.name}] 🚪 Entering context")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            print(f"[{self.name}] ✅ Exiting normally")
        else:
            print(f"[{self.name}] ❌ Exiting with error: {exc_type.__name__}")
        return False  # Don't suppress exceptions


print("\n📝 Test 1.1: Normal execution")
with SimpleLogger("test1") as logger:
    print("   Inside context - doing work...")

print("\n📝 Test 1.2: With exception")
try:
    with SimpleLogger("test2") as logger:
        print("   Inside context - about to crash...")
        raise ValueError("Oops! Something went wrong!")
except ValueError as e:
    print(f"   Exception caught outside: {e}")

print("\n✅ OBSERVATION:")
print("   • __enter__ called when entering 'with' block")
print("   • __exit__ called when leaving 'with' block")
print("   • __exit__ called EVEN IF exception occurs")
print("   • Exception propagates because we return False")


# =============================================================================
# EXERCISE 2: Return True vs False
# =============================================================================

print("\n\n" + "=" * 70)
print("EXERCISE 2: Exception Suppression (return True vs False)")
print("=" * 70)


class ErrorSuppressor:
    """Suppresses exceptions by returning True."""

    def __enter__(self):
        print("   Entering suppressor...")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            print(f"   ⚠️  Suppressing error: {exc_type.__name__}")
            return True  # SUPPRESS exception
        return False


class ErrorPropagator:
    """Propagates exceptions by returning False."""

    def __enter__(self):
        print("   Entering propagator...")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            print(f"   📢 Propagating error: {exc_type.__name__}")
            return False  # PROPAGATE exception
        return False


print("\n📝 Test 2.1: Suppressor (return True)")
with ErrorSuppressor():
    raise ValueError("Error 1")
print("   ➡️  Code continues! Exception was suppressed.\n")

print("📝 Test 2.2: Propagator (return False)")
try:
    with ErrorPropagator():
        raise ValueError("Error 2")
    print("   ➡️  This line never executes")
except ValueError:
    print("   ➡️  Exception caught outside context\n")

print("✅ CRITICAL UNDERSTANDING:")
print("   • return True  → Exception SUPPRESSED (dangerous!)")
print("   • return False → Exception PROPAGATES (correct for UnitOfWork)")
print("   • For UnitOfWork: ALWAYS return False")


# =============================================================================
# EXERCISE 3: Resource Management (File Simulation)
# =============================================================================

print("\n\n" + "=" * 70)
print("EXERCISE 3: Resource Management Pattern")
print("=" * 70)


class FileSimulator:
    """Simulates file handling with context manager."""

    def __init__(self, filename):
        self.filename = filename
        self.is_open = False

    def __enter__(self):
        print(f"   📂 Opening {self.filename}")
        self.is_open = True
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        print(f"   🔒 Closing {self.filename}")
        self.is_open = False
        if exc_type is not None:
            print(f"   ⚠️  Error occurred, but file still closed: {exc_type.__name__}")
        return False

    def write(self, data):
        if not self.is_open:
            raise RuntimeError("File not open!")
        print(f"   ✍️  Writing: {data}")


print("\n📝 Test 3.1: Normal file operations")
with FileSimulator("data.txt") as f:
    f.write("Hello")
    f.write("World")
print(f"   Is file still open? {f.is_open}\n")

print("📝 Test 3.2: File operations with error")
try:
    with FileSimulator("data.txt") as f:
        f.write("Hello")
        raise IOError("Disk full!")
        f.write("World")  # Never executed
except IOError:
    print(f"   Exception handled")
print(f"   Is file still open? {f.is_open}\n")

print("✅ KEY PATTERN:")
print("   • Resource acquired in __enter__")
print("   • Resource ALWAYS released in __exit__")
print("   • Cleanup happens even if exception occurs")
print("   • This is exactly what UnitOfWork needs for sessions!")


# =============================================================================
# EXERCISE 4: Transaction Simulation
# =============================================================================

print("\n\n" + "=" * 70)
print("EXERCISE 4: Transaction Pattern (UnitOfWork Preview)")
print("=" * 70)


class TransactionSimulator:
    """Simulates database transaction behavior."""

    def __init__(self):
        self.changes = []
        self.committed = False

    def __enter__(self):
        print("   🔄 BEGIN TRANSACTION")
        self.changes = []
        self.committed = False
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            print("   ⏪ ROLLBACK (exception occurred)")
            self.changes = []
        elif not self.committed:
            print("   ⚠️  ROLLBACK (forgot to commit!)")
            self.changes = []
        else:
            print("   ✅ Transaction complete")
        print("   🔚 Transaction closed\n")
        return False

    def add(self, item):
        print(f"   ➕ Adding: {item}")
        self.changes.append(item)

    def commit(self):
        print("   💾 COMMITTING changes...")
        self.committed = True


print("\n📝 Test 4.1: Successful transaction")
with TransactionSimulator() as tx:
    tx.add("User 1")
    tx.add("Order 1")
    tx.commit()

print("📝 Test 4.2: Failed transaction")
try:
    with TransactionSimulator() as tx:
        tx.add("User 2")
        raise ValueError("Connection lost")
        tx.commit()
except ValueError:
    print("   (Exception caught)")

print("📝 Test 4.3: Forgot to commit")
with TransactionSimulator() as tx:
    tx.add("User 3")
    # No commit call!

print("✅ FINAL PATTERN (UnitOfWork):")
print("   • __enter__: Start transaction")
print("   • Operations: Accumulate changes in session")
print("   • commit(): Persist changes")
print("   • __exit__: Rollback if exception OR if not committed")
