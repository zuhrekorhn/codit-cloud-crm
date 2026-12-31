from django.db import migrations


class Migration(migrations.Migration):
    """Denetim kaydı değiştirilemez ve silinemez."""

    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE FUNCTION accounts_auditlog_append_only() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'denetim kaydı değiştirilemez';
            END;
            $$ LANGUAGE plpgsql;
            CREATE TRIGGER auditlog_no_change BEFORE UPDATE OR DELETE ON accounts_auditlog
                FOR EACH ROW EXECUTE FUNCTION accounts_auditlog_append_only();
            CREATE TRIGGER auditlog_no_truncate BEFORE TRUNCATE ON accounts_auditlog
                FOR EACH STATEMENT EXECUTE FUNCTION accounts_auditlog_append_only();
            """,
            reverse_sql="""
            DROP TRIGGER auditlog_no_change ON accounts_auditlog;
            DROP TRIGGER auditlog_no_truncate ON accounts_auditlog;
            DROP FUNCTION accounts_auditlog_append_only();
            """,
        )
    ]
