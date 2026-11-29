from app.config import normalise_postgres_url


def test_supabase_scheme_normalised_to_psycopg():
    assert (
        normalise_postgres_url("postgres://u:p@host:6543/db")
        == "postgresql+psycopg://u:p@host:6543/db"
    )
    assert (
        normalise_postgres_url("postgresql://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )


def test_supabase_supa_param_stripped():
    # Real failure on Vercel: psycopg.ProgrammingError: invalid connection option "supa"
    url = "postgres://u:p@aws-1-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require&supa=base-pooler.x"
    assert (
        normalise_postgres_url(url)
        == "postgresql+psycopg://u:p@aws-1-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require"
    )


def test_explicit_driver_and_sqlite_untouched():
    assert (
        normalise_postgres_url("postgresql+psycopg://u:p@host/db")
        == "postgresql+psycopg://u:p@host/db"
    )
    assert normalise_postgres_url("sqlite:///./x.db") == "sqlite:///./x.db"
