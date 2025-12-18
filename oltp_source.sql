PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS pirates (
    pirate_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    rank TEXT NOT NULL,
    experience_years INTEGER DEFAULT 0,
    treasure_share_percent REAL DEFAULT 5.0,
    join_date DATE DEFAULT CURRENT_DATE,
    is_active BOOLEAN DEFAULT 1,
    notes TEXT

CREATE TABLE IF NOT EXISTS ships (
    ship_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ship_name TEXT NOT NULL UNIQUE,
    captain_id INTEGER,
    capacity_kg REAL NOT NULL,
    crew_size INTEGER DEFAULT 0,
    condition TEXT,
    launch_year INTEGER,
    FOREIGN KEY (captain_id) REFERENCES pirates(pirate_id)
);

CREATE TABLE IF NOT EXISTS locations (
    location_id INTEGER PRIMARY KEY AUTOINCREMENT,
    location_name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    danger_level INTEGER,
    description TEXT,
    discovered_date DATE
);

CREATE TABLE IF NOT EXISTS treasure_types (
    type_id INTEGER PRIMARY KEY AUTOINCREMENT,
    type_name TEXT NOT NULL UNIQUE,
    base_value_per_unit REAL NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS treasures (
    treasure_id INTEGER PRIMARY KEY AUTOINCREMENT,
    treasure_name TEXT NOT NULL,
    type_id INTEGER NOT NULL,
    location_id INTEGER,
    estimated_value REAL,
    weight_kg REAL,
    status TEXT DEFAULT 'Легенда',
    discovery_date DATE,
    notes TEXT,
    FOREIGN KEY (type_id) REFERENCES treasure_types(type_id),
    FOREIGN KEY (location_id) REFERENCES locations(location_id)
);

CREATE TABLE IF NOT EXISTS expeditions (
    expedition_id INTEGER PRIMARY KEY AUTOINCREMENT,
    expedition_name TEXT NOT NULL,
    ship_id INTEGER NOT NULL,
    treasure_id INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    status TEXT DEFAULT 'Запланована',
    success_rate INTEGER,
    notes TEXT,
    FOREIGN KEY (ship_id) REFERENCES ships(ship_id),
    FOREIGN KEY (treasure_id) REFERENCES treasures(treasure_id)
);

CREATE TABLE IF NOT EXISTS expedition_crew (
    crew_id INTEGER PRIMARY KEY AUTOINCREMENT,
    expedition_id INTEGER NOT NULL,
    pirate_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    joined_date DATE DEFAULT CURRENT_DATE,
    FOREIGN KEY (expedition_id) REFERENCES expeditions(expedition_id),
    FOREIGN KEY (pirate_id) REFERENCES pirates(pirate_id)
);
