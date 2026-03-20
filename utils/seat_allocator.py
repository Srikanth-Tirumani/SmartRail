def allocate_seat(train):
    """
    Auto allocate next available seat
    """
    seat_no = train.total_seats - train.available_seats + 1
    return f"S{seat_no}"
