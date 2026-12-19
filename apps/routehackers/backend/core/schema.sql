-- Storage schema, guide section 3. Definitions of characteristics and sources are not stored here: they are read from YAML.
CREATE TABLE IF NOT EXISTS hotels (
  hotel_id TEXT PRIMARY KEY,        -- osm_way_123 / osm_node_123
  name TEXT, lat REAL, lon REAL,
  osm_tags TEXT,                    -- JSON
  building_geom TEXT,               -- WKT of the building outline (EPSG:4326) or NULL
  building_levels INTEGER,          -- NULL = unknown
  source_version TEXT               -- OSM extract date
);
CREATE TABLE IF NOT EXISTS facades (  -- building sides, result of room_exposure
  facade_id TEXT PRIMARY KEY,       -- <hotel_id>:f<N>
  hotel_id TEXT REFERENCES hotels,
  geom TEXT,                        -- WKT of the segment
  azimuth_deg REAL,                 -- where the facade looks
  exposure TEXT CHECK (exposure IN ('street','courtyard','open_space','unknown')),  -- open_space: PM 26.10.2026
  nearest_road TEXT, nearest_road_class TEXT, nearest_road_dist_m REAL
);
CREATE TABLE IF NOT EXISTS characteristic_values (  -- CharacteristicValue contract
  id INTEGER PRIMARY KEY,
  hotel_id TEXT REFERENCES hotels, key TEXT,
  scope_ref TEXT,                   -- NULL | facade_id | room_category:<name>
  value TEXT,                       -- JSON
  status TEXT CHECK (status IN ('confirmed','inferred','unknown','conflict')),
  method TEXT, source TEXT,         -- source: JSON {id, name, version, url}
  evidence TEXT,                    -- JSON: calculation params or hotelier quote
  confidence REAL, confidence_basis TEXT,
  retrieved_at TEXT, valid_until TEXT,
  is_current INTEGER DEFAULT 1      -- old values are kept as evidence
);
CREATE TABLE IF NOT EXISTS hotelier_questions (
  id INTEGER PRIMARY KEY, hotel_id TEXT, key TEXT,
  reason TEXT,                      -- unknown | conflict | low_confidence | risk_check
  question TEXT, asked_at TEXT, answer_text TEXT, answered_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_trace (
  id INTEGER PRIMARY KEY, hotel_id TEXT, key TEXT,
  step INTEGER, action TEXT, tool TEXT, input TEXT, output TEXT, decided TEXT, ts TEXT
);
CREATE INDEX IF NOT EXISTS idx_values_hotel_key ON characteristic_values (hotel_id, key, is_current);
CREATE INDEX IF NOT EXISTS idx_facades_hotel ON facades (hotel_id);
