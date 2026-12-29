-- Data as received. Modelling happens later, in dbt.
CREATE TABLE IF NOT EXISTS raw_grid (
    field      text      NOT NULL,
    local_time timestamp NOT NULL, -- Irish clock time, as sent by EirGrid
    value      real      NOT NULL,
    loaded_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (field, local_time)
);

CREATE TABLE IF NOT EXISTS raw_weather (
    site        text        NOT NULL,
    valid_time  timestamptz NOT NULL,
    temperature real,
    wind_speed  real,
    cloud_cover real,
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (site, valid_time)
);

CREATE TABLE IF NOT EXISTS load_runs (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source      text        NOT NULL,
    first_day   date        NOT NULL,
    last_day    date        NOT NULL,
    rows_loaded integer     NOT NULL,
    problems    text,
    finished_at timestamptz NOT NULL DEFAULT now()
);
