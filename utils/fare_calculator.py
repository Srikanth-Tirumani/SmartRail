def calculate_fare(base_fare, class_type):
    """
    Calculate dynamic fare based on class type.
    Multipliers match the booking form options.
    """
    multiplier = {
        "General": 1.0,
        "Sleeper": 1.10,
        "3AC": 1.25,
        "2AC": 1.40,
        "1AC": 1.60
    }

    return round(base_fare * multiplier.get(class_type, 1.0), 2)
