-- Table: public.chunks

-- DROP TABLE IF EXISTS public.chunks;

CREATE TABLE IF NOT EXISTS public.chunks
(
    chunk_id text COLLATE pg_catalog."default" NOT NULL,
    title text COLLATE pg_catalog."default" NOT NULL,
    page integer NOT NULL,
    content text COLLATE pg_catalog."default" NOT NULL,
    CONSTRAINT chunks_pkey PRIMARY KEY (chunk_id),
    CONSTRAINT chunks_page_check CHECK (page > 0)
)

TABLESPACE pg_default;

ALTER TABLE IF EXISTS public.chunks
    OWNER to internhub_qa_user;