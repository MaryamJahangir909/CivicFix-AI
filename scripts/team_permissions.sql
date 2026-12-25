-- Run as civicfix_migrator after applying c841cf530ad2.
BEGIN;
DO $$
BEGIN
    IF current_database() <> 'civicfix_dev' OR current_user <> 'civicfix_migrator'
        OR NOT EXISTS (SELECT 1 FROM public.alembic_version WHERE version_num IN ('c841cf530ad2', 'e726ab01c931'))
    THEN
        RAISE EXCEPTION 'Expected Phase 3C development database and migration owner';
    END IF;
END $$;
GRANT INSERT (code, name) ON public.departments TO civicfix_app;
GRANT USAGE ON SEQUENCE public.departments_id_seq TO civicfix_app;
GRANT SELECT, INSERT ON public.assignment_scope TO civicfix_app;
COMMIT;
