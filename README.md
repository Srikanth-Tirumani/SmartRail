# 🚆 SmartRail Reservation System

SmartRail is a modern, responsive, and full-featured railway reservation platform built with Python (Flask). It provides an intuitive interface for searching trains, booking tickets, managing a digital wallet, and tracking live train statuses, alongside a comprehensive admin dashboard.

## ✨ Features

- **Smart Search & Booking:** Search for trains between cities, select your preferred travel class (1A, 2A, 3A, SL, GN), and choose your berth preference.
- **Dynamic Seat Availability:** Real-time seat tracking and auto-waitlist functionality.
- **Integrated Wallet System:** Top up your SmartRail wallet and enjoy seamless, zero-friction ticket purchases and instant refunds on cancellations.
- **Live Train Status & PNR Tracking:** Check exactly where your train is and the current status of your ticket instantly.
- **E-Tickets:** Download gorgeous, boarding-ready PDF e-tickets directly to your device.
- **Admin Dashboard:** A secured backend panel to manage users, edit train schedules, and view revenue analytics.
- **Responsive Premium UI:** A beautiful, glassmorphism-inspired user interface featuring full Light and Dark mode support that looks amazing on both desktop and mobile.

## 🚀 Tech Stack

- **Backend:** Python, Flask, SQLite (SQLAlchemy)
- **Frontend:** HTML5, Vanilla CSS3 (Custom Design System), JavaScript
- **Deployment-Ready:** Configured for WSGI servers like Gunicorn.

## 🛠️ Local Development Setup

To run this project locally, follow these steps:

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YourUsername/SmartRail.git
   cd SmartRail
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install the dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application:**
   ```bash
   python app.py
   ```
   The application will be running at `http://127.0.0.1:5000/`.

## 🌐 Deployment (Render.com)

1. Connect your GitHub repository to Render as a **Web Service**.
2. **Environment:** `Python 3`
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `gunicorn app:app`

## 📄 License
This project is for educational and portfolio purposes. 
