CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT DEFAULT 'user'
);

CREATE TABLE trains (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    train_name TEXT,
    source TEXT,
    destination TEXT,
    departure_time TEXT,
    arrival_time TEXT,
    total_seats INTEGER,
    available_seats INTEGER,
    fare REAL
);

CREATE TABLE bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    train_id INTEGER,
    pnr TEXT,
    passenger_name TEXT,
    class_type TEXT,
    seat_number TEXT,
    booking_date TEXT,
    status TEXT DEFAULT 'CONFIRMED',
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(train_id) REFERENCES trains(id)
);
