import random
import string

def generate_pnr(length=10):
    """
    Generate unique numeric PNR number
    """
    return ''.join(random.choices(string.digits, k=length))
