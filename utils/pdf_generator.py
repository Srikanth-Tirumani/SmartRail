from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib import colors
import os

def generate_ticket_pdf(booking, train):
    """
    Generate booking ticket PDF
    """

    filename = f"ticket_{booking.pnr}.pdf"
    filepath = os.path.join("static", "tickets", filename)

    # Ensure directory exists
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    doc = SimpleDocTemplate(filepath)
    elements = []

    styles = getSampleStyleSheet()

    elements.append(Paragraph("<b>SmartRail Reservation Ticket</b>", styles['Title']))
    elements.append(Spacer(1, 0.5 * inch))

    elements.append(Paragraph(f"PNR: {booking.pnr}", styles['Normal']))
    elements.append(Paragraph(f"Passenger: {booking.passenger_name}", styles['Normal']))
    elements.append(Paragraph(f"Train: {train.train_name}", styles['Normal']))
    elements.append(Paragraph(f"Route: {train.source} → {train.destination}", styles['Normal']))
    elements.append(Paragraph(f"Seat: {booking.seat_number}", styles['Normal']))
    elements.append(Paragraph(f"Class: {booking.class_type}", styles['Normal']))
    elements.append(Paragraph(f"Status: {booking.status}", styles['Normal']))

    doc.build(elements)

    return filepath
