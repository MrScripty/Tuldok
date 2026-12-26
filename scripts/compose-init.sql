-- The image runs this once, on first initialization of the database volume.
\getenv app_password TULDOK_PASSWORD
CREATE ROLE tuldok_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
ALTER DATABASE :"DBNAME" OWNER TO tuldok_app;
