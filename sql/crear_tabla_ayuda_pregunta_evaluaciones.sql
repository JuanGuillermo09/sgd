CREATE TABLE IF NOT EXISTS public.ayuda_pregunta_evaluaciones (
    id SERIAL PRIMARY KEY,
    pregunta_evaluaciones_id INTEGER NOT NULL UNIQUE
        REFERENCES public.pregunta_evaluaciones(id),
    palabras_clave TEXT,
    explicacion TEXT NOT NULL,
    orientacion TEXT NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_user BIGINT NOT NULL,
    created_date TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    updated_user BIGINT NOT NULL,
    updated_date TIMESTAMP WITHOUT TIME ZONE NOT NULL
);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'ayuda_pregunta_evaluaciones'
          AND column_name = 'pregunta_evaluacion_id'
    ) AND NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'ayuda_pregunta_evaluaciones'
          AND column_name = 'pregunta_evaluaciones_id'
    ) THEN
        ALTER TABLE public.ayuda_pregunta_evaluaciones
            RENAME COLUMN pregunta_evaluacion_id TO pregunta_evaluaciones_id;
    END IF;
END
$$;
