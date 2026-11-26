import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from .models import UserProfile, ContactSubmission, Campus, Celebration, Gallery, CarouselImage


class BasicViewTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_home_page(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)

    def test_gallery_page(self):
        response = self.client.get(reverse('gallery'))
        self.assertEqual(response.status_code, 200)

    def test_contact_page_get(self):
        response = self.client.get(reverse('contact'))
        self.assertEqual(response.status_code, 200)

    def test_about_page(self):
        response = self.client.get(reverse('aboutSchool'))
        self.assertEqual(response.status_code, 200)

    def test_health_check(self):
        response = self.client.get(reverse('health_check'))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'healthy')

    def test_contact_page_post_valid(self):
        response = self.client.post(reverse('contact'), {
            'name': 'Test User',
            'email': 'test@example.com',
            'phone': '1234567890',
            'subject': 'Test Subject',
            'message': 'Test message body',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactSubmission.objects.count(), 1)

    def test_contact_page_post_invalid(self):
        response = self.client.post(reverse('contact'), {
            'name': '',
            'email': 'bad',
            'subject': '',
            'message': '',
        })
        self.assertEqual(response.status_code, 200)

    def test_error_404(self):
        response = self.client.get('/nonexistent-page/')
        self.assertEqual(response.status_code, 404)

    def test_multiple_campus_pages(self):
        for slug in ['chandkheda', 'chattral', 'iffco', 'kadi', 'shela']:
            response = self.client.get(reverse(slug))
            self.assertEqual(response.status_code, 200)


class FormValidationTests(TestCase):
    """Uploads that would look broken on the site are rejected with a message."""

    @staticmethod
    def image(width, height, name='photo.jpg'):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        buf = BytesIO()
        Image.new('RGB', (width, height), (10, 40, 80)).save(buf, format='JPEG')
        return SimpleUploadedFile(name, buf.getvalue(), content_type='image/jpeg')

    def test_campus_photo_too_small_is_rejected(self):
        from .forms import CampusForm

        form = CampusForm(
            data={'slug': 'test-campus', 'name': 'Test Campus', 'is_active': 'on'},
            files={'photo': self.image(400, 300)},
        )
        self.assertFalse(form.is_valid())
        self.assertIn('too small', str(form.errors['photo']))

    def test_campus_photo_large_enough_passes(self):
        from .forms import CampusForm

        form = CampusForm(
            data={'slug': 'test-campus', 'name': 'Test Campus', 'is_active': 'on'},
            files={'photo': self.image(1600, 900)},
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_gallery_bulk_photo_too_small_names_the_file(self):
        from .forms import GalleryForm

        form = GalleryForm(
            data={'name': 'Sports Day', 'category': 'sports', 'date_created': '2026-01-01 10:00:00'},
            files={'bulk_images': [self.image(500, 400, 'tiny-shot.jpg')]},
        )
        self.assertFalse(form.is_valid())
        message = str(form.errors['bulk_images'])
        self.assertIn('tiny-shot.jpg', message)
        self.assertIn('too small', message)

    def test_gallery_bulk_photo_large_enough_passes(self):
        from .forms import GalleryForm

        form = GalleryForm(
            data={'name': 'Sports Day', 'category': 'sports', 'date_created': '2026-01-01 10:00:00'},
            files={'bulk_images': [self.image(1000, 700, 'fine.jpg')]},
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_carousel_hero_too_small_is_rejected(self):
        from .forms import CarouselImageForm

        form = CarouselImageForm(files={'image': self.image(800, 400)})
        self.assertFalse(form.is_valid())
        self.assertIn('too small', str(form.errors['image']))


class ModelTests(TestCase):
    def setUp(self):
        import tempfile
        from django.test import override_settings

        self._media = tempfile.mkdtemp()
        self._override = override_settings(MEDIA_ROOT=self._media)
        self._override.enable()
        self.addCleanup(self._override.disable)

    def test_gallery_image_creates_a_grid_thumbnail(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .models import GalleryImage

        gallery = Gallery.objects.create(name='Sports Day', category='sports')
        buf = BytesIO()
        Image.new('RGB', (2000, 1400), (20, 60, 90)).save(buf, format='JPEG')
        photo = GalleryImage.objects.create(
            gallery=gallery,
            image=SimpleUploadedFile('wide.jpg', buf.getvalue(), content_type='image/jpeg'),
        )

        gallery.refresh_from_db()
        self.assertTrue(gallery.thumbnail)
        with Image.open(gallery.thumbnail.path) as thumb:
            self.assertLessEqual(max(thumb.size), 640)
        self.assertTrue(photo.image)

    def test_contact_submission_str(self):
        submission = ContactSubmission.objects.create(
            name='Test',
            email='test@example.com',
            subject='Hello',
            message='World',
        )
        self.assertEqual(str(submission), 'Test - Hello')

    def test_user_profile_creation_signal(self):
        user = User.objects.create(username='testuser_nopw')
        self.assertTrue(hasattr(user, 'profile'))
        self.assertIsInstance(user.profile, UserProfile)


class SiteMapTests(TestCase):
    def test_sitemap_xml(self):
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)

    def test_sitemap_with_content(self):
        """Regression: /sitemap.xml used to 500 once any Celebration or
        Gallery existed, because the sitemap called get_absolute_url()
        which neither model defines. An empty test DB hid it, so this
        test deliberately creates content first."""
        from django.utils import timezone
        from .models import Celebration, Gallery
        Celebration.objects.create(festivalname='Sitemap Regression',
                                   date=timezone.now())
        Gallery.objects.create(name='Sitemap Regression Gallery',
                               category='event')
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<loc>')

    def test_robots_txt(self):
        response = self.client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Disallow')


class ApiTests(TestCase):
    """The Next.js frontend reads these four lists and posts the contact form."""

    def setUp(self):
        self.campus = Campus.objects.create(
            slug='chattral', name='Chhatral', board='CBSE',
            affiliation_number='430302', timings='8:00 am to 2:00 pm',
        )
        self.gallery = Gallery.objects.create(name='Sports Day', category='sports')
        self.celebration = Celebration.objects.create(
            festivalname='Diwali', date=timezone.now(), campus=self.campus,
        )
        CarouselImage.objects.create(title='Slide', order=1)

    def test_list_endpoints_return_json_arrays(self):
        for path in ('/api/carousel/', '/api/celebrations/', '/api/galleries/', '/api/campuses/'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIsInstance(response.json(), list, path)

    def test_content_shapes(self):
        celebration = self.client.get('/api/celebrations/').json()[0]
        self.assertEqual(celebration['festivalname'], 'Diwali')
        self.assertEqual(celebration['campus']['slug'], 'chattral')
        self.assertEqual(celebration['photo_count'], 0)

        gallery = self.client.get('/api/galleries/').json()[0]
        self.assertEqual(gallery['name'], 'Sports Day')
        self.assertEqual(gallery['image_count'], 0)

        campus = self.client.get('/api/campuses/').json()[0]
        self.assertEqual(campus['slug'], 'chattral')
        self.assertEqual(campus['documents'], [])

    def test_contact_post_saves_and_links_campus(self):
        response = self.client.post(
            '/api/contact/',
            data=json.dumps({
                'name': 'Test Parent',
                'email': 'parent@example.com',
                'phone': '1234567890',
                'campus': self.campus.id,
                'subject': 'Admission',
                'message': 'Please share the fee structure.',
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        submission = ContactSubmission.objects.get()
        self.assertEqual(submission.campus, self.campus)

    def test_contact_post_rejects_incomplete_payload(self):
        response = self.client.post(
            '/api/contact/',
            data=json.dumps({'name': '', 'email': 'bad'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        errors = response.json()['errors']
        self.assertIn('email', errors)
        self.assertIn('message', errors)
        self.assertEqual(ContactSubmission.objects.count(), 0)

    def test_contact_post_honeypot_silently_drops(self):
        response = self.client.post(
            '/api/contact/',
            data=json.dumps({
                'name': 'Spam Bot',
                'email': 'bot@example.com',
                'subject': 'Buy pills',
                'message': 'Cheap offers',
                'website': 'https://spam.example',
            }),
            content_type='application/json',
        )
        # Bots get a success answer so they do not retry, but nothing is stored.
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['ok'])
        self.assertEqual(ContactSubmission.objects.count(), 0)


    def test_campus_detail_merges_admin_fields_and_defaults(self):
        response = self.client.get('/api/campus/chattral/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['board'], 'CBSE')
        self.assertEqual(data['affiliation_number'], '430302')
        self.assertEqual(data['documents'], [])

        fallback = self.client.get('/api/campus/shela/').json()
        self.assertEqual(fallback['name'], 'Shela')
        self.assertEqual(fallback['board'], '')
        self.assertEqual(fallback['classes'], 'Playgroup to Grade 8')
        self.assertEqual(fallback['affiliation_label'], 'Contact number')
        self.assertEqual(fallback['hero_image'], 'image/Shela-school-image.jpeg')
        self.assertIn('Nitya Shanti Bhavan', fallback['address'])
        self.assertIn('Anand Elegance', fallback['address'])
        self.assertNotIn('VIP Road', fallback['address'])

        self.assertEqual(self.client.get('/api/campus/unknown/').status_code, 404)

    def test_campus_address_from_admin(self):
        self.campus.address = 'Station Road, Chhatral'
        self.campus.save()
        detail = self.client.get('/api/campus/chattral/').json()
        self.assertEqual(detail['address'], 'Station Road, Chhatral')
        listed = self.client.get('/api/campuses/').json()[0]
        self.assertEqual(listed['address'], 'Station Road, Chhatral')

    def test_config_lists_category_and_type_choices(self):
        data = self.client.get('/api/config/').json()
        categories = [item['value'] for item in data['gallery_categories']]
        types = [item['value'] for item in data['celebration_types']]
        self.assertIn('sports', categories)
        self.assertIn('festival', types)
        self.assertEqual(len(categories), len(Gallery.CATEGORY_CHOICES))

    def test_contact_get_is_not_allowed(self):
        self.assertEqual(self.client.get('/api/contact/').status_code, 405)

class DisclosureSeedTests(TestCase):
    """The disclosure PDFs on disk are registered against the CBSE campus."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        from django.test import override_settings

        media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=media)
        self.override.enable()
        self.addCleanup(self.override.disable)

        folder = Path(media) / 'campus' / 'documents'
        folder.mkdir(parents=True)
        (folder / '3._NOC_CERTIFICATE-CBSE.pdf').write_bytes(b'%PDF-1.4 test')
        (folder / '1._Affiliation_Letter_2026_to_2031.pdf').write_bytes(b'%PDF-1.4 test')

        # Stored slug is the display name, the route slug is "chattral".
        self.campus = Campus.objects.create(slug='Chhatral', name='Chhatral', board='CBSE')

    def test_registers_documents_against_the_cbse_campus(self):
        from io import StringIO
        from django.core.management import call_command
        from .models import CampusDocument

        call_command('seed_campus_documents', campus='chattral', stdout=StringIO())
        self.assertEqual(CampusDocument.objects.count(), 2)
        titles = list(CampusDocument.objects.values_list('title', flat=True))
        self.assertTrue(any('NOC Certificate CBSE' in title for title in titles))
        for document in CampusDocument.objects.all():
            self.assertEqual(document.campus, self.campus)
            self.assertTrue(document.file.name.startswith('campus/documents/'))

    def test_running_twice_creates_nothing_extra(self):
        from io import StringIO
        from django.core.management import call_command
        from .models import CampusDocument

        call_command('seed_campus_documents', campus='chattral', stdout=StringIO())
        call_command('seed_campus_documents', campus='chattral', stdout=StringIO())
        self.assertEqual(CampusDocument.objects.count(), 2)

class CampusSlugResolutionTests(TestCase):
    """Rows store display-name slugs, so route slugs must still find them."""

    def test_detail_api_resolves_route_slug_to_display_slug_row(self):
        from .models import CampusDocument
        from django.core.files.base import ContentFile

        campus = Campus.objects.create(
            slug='Chhatral', name='Chhatral', board='CBSE',
            address='Station Road, Chhatral', is_active=True,
        )
        CampusDocument.objects.create(
            campus=campus, title='NOC Certificate', order=1,
            file=ContentFile(b'%PDF-1.4', name='noc.pdf'),
        )

        data = self.client.get('/api/campus/chattral/').json()
        self.assertEqual(data['address'], 'Station Road, Chhatral')
        self.assertEqual(len(data['documents']), 1)
        self.assertEqual(data['documents'][0]['title'], 'NOC Certificate')
