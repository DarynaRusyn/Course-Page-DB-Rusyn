CREATE TABLE IF NOT EXISTS dim_pirates (
    pirate_key INTEGER PRIMARY KEY AUTOINCREMENT,
    pirate_id INTEGER NOT NULL,
    pirate_name TEXT NOT NULL,
    rank TEXT NOT NULL,
    experience_level TEXT,
    skill_category TEXT,
    crew_role TEXT,
    valid_from DATE NOT NULL,
    valid_to DATE,
    is_current BOOLEAN DEFAULT 1,
    version INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS dim_ships (
    ship_key INTEGER PRIMARY KEY AUTOINCREMENT,
    ship_id INTEGER NOT NULL,
    ship_name TEXT NOT NULL,
    ship_class TEXT,
    capacity_category TEXT,
    condition_rating INTEGER,
    age_category TEXT,
    valid_from DATE NOT NULL,
    valid_to DATE,
    is_current BOOLEAN DEFAULT 1
);

CREATE TABLE IF NOT EXISTS dim_locations (
    location_key INTEGER PRIMARY KEY AUTOINCREMENT,
    location_id INTEGER NOT NULL,
    location_name TEXT NOT NULL,
    region TEXT,
    danger_category TEXT,
    climate_zone TEXT,
    accessibility TEXT,
    coordinates_quadrant TEXT,
    last_updated DATE
);

CREATE TABLE IF NOT EXISTS dim_treasure_types (
    treasure_type_key INTEGER PRIMARY KEY AUTOINCREMENT,
    treasure_type_id INTEGER NOT NULL,
    type_name TEXT NOT NULL,
    category TEXT,
    rarity TEXT,
    historical_period TEXT,
    value_category TEXT
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    day INTEGER NOT NULL,
    month INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    year INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    quarter_name TEXT NOT NULL,
    season TEXT,
    is_weekend BOOLEAN,
    day_of_week TEXT,
    week_of_year INTEGER,
    sailing_season TEXT
);

CREATE TABLE IF NOT EXISTS dim_status (
    status_key INTEGER PRIMARY KEY AUTOINCREMENT,
    status_name TEXT NOT NULL UNIQUE,
    status_category TEXT,
    is_successful BOOLEAN,
    description TEXT
);

CREATE TABLE IF NOT EXISTS fact_expeditions (
    expedition_key INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    ship_key INTEGER NOT NULL,
    location_key INTEGER NOT NULL,
    treasure_type_key INTEGER NOT NULL,
    captain_key INTEGER NOT NULL,
    status_key INTEGER NOT NULL,
    expedition_id INTEGER NOT NULL,
    treasure_value_found REAL DEFAULT 0,
    treasure_weight_kg REAL DEFAULT 0,
    crew_size INTEGER DEFAULT 0,
    duration_days INTEGER DEFAULT 0,
    fuel_cost REAL DEFAULT 0,
    supply_cost REAL DEFAULT 0,
    repair_cost REAL DEFAULT 0,
    success_rate_percent REAL,
    risk_score REAL,
    efficiency_rating REAL,
    profit_margin REAL,
    roi_percent REAL,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    FOREIGN KEY (ship_key) REFERENCES dim_ships(ship_key),
    FOREIGN KEY (location_key) REFERENCES dim_locations(location_key),
    FOREIGN KEY (treasure_type_key) REFERENCES dim_treasure_types(treasure_type_key),
    FOREIGN KEY (captain_key) REFERENCES dim_pirates(pirate_key),
    FOREIGN KEY (status_key) REFERENCES dim_status(status_key)
);

CREATE TABLE IF NOT EXISTS fact_treasure_distribution (
    distribution_key INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    pirate_key INTEGER NOT NULL,
    expedition_key INTEGER NOT NULL,
    share_amount REAL NOT NULL,
    share_percentage REAL,
    tax_amount REAL DEFAULT 0,
    net_amount REAL,
    payment_method TEXT,
    distribution_id INTEGER NOT NULL,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    FOREIGN KEY (pirate_key) REFERENCES dim_pirates(pirate_key),
    FOREIGN KEY (expedition_key) REFERENCES fact_expeditions(expedition_key)
);

CREATE TABLE IF NOT EXISTS fact_monthly_summary (
    summary_key INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    total_expeditions INTEGER DEFAULT 0,
    successful_expeditions INTEGER DEFAULT 0,
    total_treasure_value REAL DEFAULT 0,
    total_costs REAL DEFAULT 0,
    total_profit REAL DEFAULT 0,
    avg_crew_size REAL,
    avg_duration_days REAL,
    avg_success_rate REAL,
    success_rate_percent REAL,
    profit_margin_percent REAL,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

CREATE TABLE IF NOT EXISTS bridge_expedition_crew (
    bridge_key INTEGER PRIMARY KEY AUTOINCREMENT,
    expedition_key INTEGER NOT NULL,
    pirate_key INTEGER NOT NULL,
    role_type TEXT,
    participation_percent REAL DEFAULT 100.0,
    FOREIGN KEY (expedition_key) REFERENCES fact_expeditions(expedition_key),
    FOREIGN KEY (pirate_key) REFERENCES dim_pirates(pirate_key),
    UNIQUE(expedition_key, pirate_key)
);

CREATE TABLE IF NOT EXISTS etl_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_name TEXT NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    status TEXT,
    rows_processed INTEGER DEFAULT 0,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_fact_exp_date ON fact_expeditions(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_exp_ship ON fact_expeditions(ship_key);
CREATE INDEX IF NOT EXISTS idx_fact_exp_location ON fact_expeditions(location_key);
CREATE INDEX IF NOT EXISTS idx_fact_exp_captain ON fact_expeditions(captain_key);
CREATE INDEX IF NOT EXISTS idx_fact_exp_status ON fact_expeditions(status_key);

CREATE INDEX IF NOT EXISTS idx_fact_dist_date ON fact_treasure_distribution(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_dist_pirate ON fact_treasure_distribution(pirate_key);
CREATE INDEX IF NOT EXISTS idx_fact_dist_exp ON fact_treasure_distribution(expedition_key);

CREATE INDEX IF NOT EXISTS idx_exp_date_status ON fact_expeditions(date_key, status_key);
CREATE INDEX IF NOT EXISTS idx_exp_ship_date ON fact_expeditions(ship_key, date_key);

CREATE INDEX IF NOT EXISTS idx_pirates_current ON dim_pirates(pirate_id, is_current);
CREATE INDEX IF NOT EXISTS idx_ships_current ON dim_ships(ship_id, is_current);

CREATE VIEW IF NOT EXISTS v_expedition_analysis AS
SELECT 
    fe.expedition_key,
    fe.expedition_id,
    d.full_date,
    d.year,
    d.quarter_name,
    d.month_name,
    s.ship_name,
    s.ship_class,
    p.pirate_name,
    p.rank,
    l.location_name,
    l.region,
    l.danger_category,
    tt.type_name,
    tt.category,
    st.status_name,
    fe.treasure_value_found,
    fe.crew_size,
    fe.duration_days,
    fe.success_rate_percent,
    fe.fuel_cost + fe.supply_cost + fe.repair_cost,
    fe.profit_margin,
    fe.roi_percent
FROM fact_expeditions fe
JOIN dim_date d ON fe.date_key = d.date_key
JOIN dim_ships s ON fe.ship_key = s.ship_key
JOIN dim_pirates p ON fe.captain_key = p.pirate_key
JOIN dim_locations l ON fe.location_key = l.location_key
JOIN dim_treasure_types tt ON fe.treasure_type_key = tt.treasure_type_key
JOIN dim_status st ON fe.status_key = st.status_key
WHERE s.is_current = 1 AND p.is_current = 1;

CREATE VIEW IF NOT EXISTS v_pirate_performance AS
SELECT 
    p.pirate_name,
    p.rank,
    p.experience_level,
    COUNT(DISTINCT fe.expedition_key),
    SUM(fe.treasure_value_found),
    AVG(fe.success_rate_percent),
    SUM(CASE WHEN st.is_successful = 1 THEN 1 ELSE 0 END),
    SUM(ftd.share_amount)
FROM dim_pirates p
LEFT JOIN fact_expeditions fe ON p.pirate_key = fe.captain_key
LEFT JOIN dim_status st ON fe.status_key = st.status_key
LEFT JOIN fact_treasure_distribution ftd ON p.pirate_key = ftd.pirate_key
WHERE p.is_current = 1
GROUP BY p.pirate_key, p.pirate_name, p.rank, p.experience_level;

CREATE VIEW IF NOT EXISTS v_regional_analysis AS
SELECT 
    l.region,
    l.danger_category,
    d.year,
    d.quarter_name,
    COUNT(fe.expedition_key),
    SUM(fe.treasure_value_found),
    AVG(fe.success_rate_percent),
    AVG(fe.duration_days),
    SUM(fe.fuel_cost + fe.supply_cost + fe.repair_cost)
FROM dim_locations l
JOIN fact_expeditions fe ON l.location_key = fe.location_key
JOIN dim_date d ON fe.date_key = d.date_key
GROUP BY l.region, l.danger_category, d.year, d.quarter_name;

CREATE VIEW IF NOT EXISTS v_treasure_trends AS
SELECT 
    d.year,
    d.month,
    d.month_name,
    tt.category,
    COUNT(fe.expedition_key),
    SUM(fe.treasure_value_found),
    AVG(fe.treasure_value_found),
    SUM(fe.treasure_weight_kg),
    SUM(fe.crew_size)
FROM fact_expeditions fe
JOIN dim_date d ON fe.date_key = d.date_key
JOIN dim_treasure_types tt ON fe.treasure_type_key = tt.treasure_type_key
GROUP BY d.year, d.month, d.month_name, tt.category
ORDER BY d.year, d.month;

CREATE VIEW IF NOT EXISTS v_ship_roi_analysis AS
SELECT 
    s.ship_name,
    s.ship_class,
    s.capacity_category,
    COUNT(fe.expedition_key),
    SUM(fe.treasure_value_found),
    SUM(fe.fuel_cost + fe.supply_cost + fe.repair_cost),
    SUM(fe.treasure_value_found) - SUM(fe.fuel_cost + fe.supply_cost + fe.repair_cost),
    AVG(fe.roi_percent),
    AVG(fe.duration_days)
FROM dim_ships s
JOIN fact_expeditions fe ON s.ship_key = fe.ship_key
WHERE s.is_current = 1
GROUP BY s.ship_name, s.ship_class, s.capacity_category;

CREATE TABLE IF NOT EXISTS mv_top_locations AS
SELECT 
    l.location_name,
    l.region,
    l.danger_category,
    COUNT(fe.expedition_key),
    SUM(fe.treasure_value_found),
    AVG(fe.success_rate_percent),
    MAX(d.full_date)
FROM dim_locations l
JOIN fact_expeditions fe ON l.location_key = fe.location_key
JOIN dim_date d ON fe.date_key = d.date_key
GROUP BY l.location_key
ORDER BY SUM(fe.treasure_value_found) DESC
LIMIT 20;

CREATE TRIGGER IF NOT EXISTS refresh_mv_top_locations
AFTER INSERT ON fact_expeditions
BEGIN
    DELETE FROM mv_top_locations;
    INSERT INTO mv_top_locations
    SELECT 
        l.location_name,
        l.region,
        l.danger_category,
        COUNT(fe.expedition_key),
        SUM(fe.treasure_value_found),
        AVG(fe.success_rate_percent),
        MAX(d.full_date)
    FROM dim_locations l
    JOIN fact_expeditions fe ON l.location_key = fe.location_key
    JOIN dim_date d ON fe.date_key = d.date_key
    GROUP BY l.location_key
    ORDER BY SUM(fe.treasure_value_found) DESC
    LIMIT 20;
END;
