# 🚆 SmartRail Reservation System

SmartRail is a premium, high-performance railway reservation platform designed for the modern Indian traveller. Features a sleek, responsive UI with both light and dark modes, real-time booking capabilities, and IRCTC-style berth selection.

![SmartRail Demo](https://images.unsplash.com/photo-1474487548417-781cb71495f3?q=80&w=1200&auto=format&fit=crop)

## ✨ Features

- **🚀 Smart Search**: Search trains by name, city, or route with live filters.
- **🛏️ Berth Preference**: IRCTC-style selection (Lower, Middle, Upper, Side).
- **📱 Live PNR**: Real-time booking status and instant tracking.
- **💳 UPI Payments**: Seamless integration for GPay, PhonePe, and Paytm via local wallet.
- **🏆 Loyalty Points**: Earn points on every booking and redeem for discounts.
- **🔄 Auto Waitlist**: Automatic confirmation logic when seats become available.
- **📄 E-Ticket PDF**: Generate and download boarding-ready PDF tickets.
- **🌗 Hybrid UI**: Premium interactive design with seamless Light/Dark mode toggling.
- **🔒 Bank-Grade Security**: Session protection, password hashing, and rate limiting.
- **📊 Admin Dashboard**: Comprehensive analytics for managing users and trains.

## 🛠️ Technology Stack

- **Backend**: Python / Flask
- **Frontend**: HTML5, Vanilla CSS, JavaScript
- **Styling**: Glassmorphism, Modern Typography (Poppins)
- **Icons**: Font Awesome 6
- **Server**: Gunicorn (for production)
- **Database**: SQLite

## 🚀 Getting Started

### Prerequisites
- Python 3.8+
- pip

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/Srikanth-Tirumani/SmartRail.git
   cd SmartRail
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Initialize the database**
   *(Ensure your database initialization script has been run if applicable)*

5. **Run the application**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

## 🌐 Deployment

This project is configured for easy deployment on **Render** or **Heroku**.
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `gunicorn app:app`

## 📄 License
This project is licensed under the MIT License.

---
*Built with ❤️ for Indian Railways travellers.*
