# Database image: MySQL with the schema and demo data loaded on first start.
FROM mysql:8.4

# Files in this folder run in alphabetical order, once, when the data
# volume is empty. The 01/02 prefixes make sure the schema loads first.
COPY schema.sql /docker-entrypoint-initdb.d/01-schema.sql
COPY seed.sql   /docker-entrypoint-initdb.d/02-seed.sql
