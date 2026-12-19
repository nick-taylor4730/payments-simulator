-- Runs once, the first time the Postgres container starts with an empty volume.
-- pytest uses this separate database so tests never touch your dev data.
CREATE DATABASE paysim_test OWNER paysim;