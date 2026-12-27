CREATE TABLE users(name TEXT PRIMARY KEY, role TEXT NOT NULL, token TEXT UNIQUE NOT NULL);
CREATE TABLE events(id INTEGER PRIMARY KEY, title TEXT, venue TEXT, starts INTEGER, capacity INTEGER CHECK(capacity>0), owner TEXT REFERENCES users, state TEXT DEFAULT 'draft');
CREATE TABLE saved(event INTEGER REFERENCES events, student TEXT REFERENCES users, PRIMARY KEY(event,student));
CREATE TABLE entries(id INTEGER PRIMARY KEY, event INTEGER REFERENCES events, student TEXT REFERENCES users, status TEXT, UNIQUE(event,student));
CREATE INDEX queue ON entries(event,status,id);
