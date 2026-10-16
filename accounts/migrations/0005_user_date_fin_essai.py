from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0004_user_profile_photo'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='date_fin_essai',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]