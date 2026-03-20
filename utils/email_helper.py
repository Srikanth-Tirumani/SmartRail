"""
Simulated email helper for SmartRail.
Prints email content to console instead of sending via SMTP.
"""

def send_booking_confirmation(booking, train):
    """Simulate sending booking confirmation email"""
    print("\n" + "=" * 50)
    print("[EMAIL] BOOKING CONFIRMATION")
    print("=" * 50)
    print(f"To: {booking.email}")
    print(f"Subject: SmartRail Booking Confirmed - PNR: {booking.pnr}")
    print("-" * 50)
    print(f"Dear {booking.passenger_name},")
    print(f"Your booking has been confirmed!")
    print(f"PNR: {booking.pnr}")
    print(f"Train: {train.train_name}")
    print(f"Route: {train.source} -> {train.destination}")
    print(f"Date: {booking.journey_date}")
    print(f"Seat: {booking.seat_number}")
    print(f"Class: {booking.class_type}")
    print(f"Fare: Rs.{booking.fare_paid}")
    print("=" * 50 + "\n")


def send_cancellation_email(booking, train):
    """Simulate sending cancellation email"""
    print("\n" + "=" * 50)
    print("[EMAIL] CANCELLATION CONFIRMATION")
    print("=" * 50)
    print(f"To: {booking.email}")
    print(f"Subject: SmartRail Booking Cancelled - PNR: {booking.pnr}")
    print("-" * 50)
    print(f"Dear {booking.passenger_name},")
    print(f"Your booking (PNR: {booking.pnr}) has been cancelled.")
    print(f"Refund of Rs.{booking.fare_paid} will be processed.")
    print("=" * 50 + "\n")


def send_password_reset_email(email, reset_link):
    """Simulate sending password reset email"""
    print("\n" + "=" * 50)
    print("[EMAIL] PASSWORD RESET")
    print("=" * 50)
    print(f"To: {email}")
    print(f"Subject: SmartRail Password Reset")
    print("-" * 50)
    print(f"Click the link below to reset your password:")
    print(f"Link: {reset_link}")
    print("(This link expires in 30 minutes)")
    print("=" * 50 + "\n")
