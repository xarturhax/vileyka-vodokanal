FROM pgvector/pgvector:0.8.2-pg17-bookworm@sha256:feb68f4f15446397d8cac7f4fe48fe4586de83160d1fc48b46283312d1a33966 AS extension
FROM postgres:17-bookworm
COPY --from=extension /usr/lib/postgresql/17/lib/vector.so /usr/lib/postgresql/17/lib/
COPY --from=extension /usr/share/postgresql/17/extension/vector* /usr/share/postgresql/17/extension/
