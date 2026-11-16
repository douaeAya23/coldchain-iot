
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("DHT", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="dht11",
            old_name="temp",
            new_name="temperature",
        ),
        migrations.RenameField(
            model_name="dht11",
            old_name="hum",
            new_name="humidity",
        ),
        migrations.RenameField(
            model_name="dht11",
            old_name="dt",
            new_name="date",
        ),
    ]
