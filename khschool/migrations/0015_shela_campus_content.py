from django.db import migrations

SHELA_ADDRESS = (
    'Beside Nitya Shanti Bhavan, Behind Anand Elegance, '
    'Near Mahadev Elegance, Shela, Ahmedabad'
)


def update_shela_campus(apps, schema_editor):
    Campus = apps.get_model('khschool', 'Campus')
    campuses = Campus.objects.filter(slug__iexact='shela') | Campus.objects.filter(
        name__iexact='shela'
    )
    for campus in campuses.distinct():
        campus.board = ''
        campus.affiliation_number = '6356000941'
        campus.address = SHELA_ADDRESS
        campus.save(update_fields=['board', 'affiliation_number', 'address'])


def restore_shela_campus(apps, schema_editor):
    Campus = apps.get_model('khschool', 'Campus')
    campuses = Campus.objects.filter(slug__iexact='shela') | Campus.objects.filter(
        name__iexact='shela'
    )
    for campus in campuses.distinct():
        campus.board = 'GSEB'
        campus.affiliation_number = '6356000941/42'
        campus.address = (
            'Nr. Anand Elegance, Nr. Mahadev Elegance, VIP Road, '
            'Shela, Ahmedabad - 380057'
        )
        campus.save(update_fields=['board', 'affiliation_number', 'address'])


class Migration(migrations.Migration):

    dependencies = [
        ('khschool', '0014_campus_address_alter_carouselimage_button_link'),
    ]

    operations = [
        migrations.RunPython(update_shela_campus, restore_shela_campus),
    ]
