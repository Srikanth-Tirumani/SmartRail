import re

def validate_password(password):
    """
    Password validation:
    - Minimum 6 characters
    - At least 1 number
    - At least 1 uppercase letter
    """
    if len(password) < 6:
        return False, "Password must be at least 6 characters"

    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"

    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least one number"

    return True, "Valid password"


def validate_email(email):
    """
    Basic email validation
    """
    pattern = r"[^@]+@[^@]+\.[^@]+"
    if re.match(pattern, email):
        return True
    return False
