from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("quizzes", "0006_quiz_is_final"),
    ]

    operations = [
        migrations.AddField(
            model_name="quiz",
            name="proctoring_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="quiz",
            name="proctoring_required",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_session_id",
            field=models.CharField(
                blank=True,
                db_index=True,
                default="",
                max_length=36,
            ),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_status",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_started_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_closed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
