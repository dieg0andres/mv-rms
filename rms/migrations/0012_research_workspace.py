"""Join the independent, additive event evidence and custody histories."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("rms", "0011_custody"), ("rms", "0011_run_event_evidence")]
    operations = []
