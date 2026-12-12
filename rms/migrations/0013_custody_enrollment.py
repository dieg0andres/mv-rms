"""Keep protected plans closed across configuration loss, restarts and restore."""
from django.db import migrations, models
from django.utils import timezone


class Migration(migrations.Migration):
    dependencies = [("rms", "0012_research_workspace")]
    operations = [
        migrations.CreateModel(
            name="CustodyEnrollment",
            fields=[
                ("plan", models.OneToOneField(on_delete=models.PROTECT, primary_key=True,
                                             serialize=False, to="rms.testplan")),
                ("recorded_at", models.DateTimeField(default=timezone.now, editable=False)),
            ],
        ),
        migrations.RunSQL("""
            CREATE TRIGGER enrollment_no_edit BEFORE UPDATE OR DELETE ON rms_custodyenrollment
                FOR EACH ROW EXECUTE FUNCTION rms_reject_row_change();
            CREATE TRIGGER enrollment_no_truncate BEFORE TRUNCATE ON rms_custodyenrollment
                FOR EACH STATEMENT EXECUTE FUNCTION rms_reject_row_change();
        """, """
            DO $$ BEGIN
                IF EXISTS (SELECT FROM rms_custodyenrollment) THEN
                    RAISE EXCEPTION 'Cannot remove active custody protection';
                END IF;
            END $$;
        """),
    ]
