from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from .models import Competition, TeamMembership, TeamRoom


class CompetitionAndTeamFinderTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username='alice_comp',
            email='alice_comp@ui.ac.id',
            password='Password123!',
        )
        self.bob = User.objects.create_user(
            username='bob_comp',
            email='bob_comp@ui.ac.id',
            password='Password123!',
        )
        self.carol = User.objects.create_user(
            username='carol_comp',
            email='carol_comp@ui.ac.id',
            password='Password123!',
        )

    def test_anonymous_user_redirected_to_login(self):
        resp = self.client.get(reverse('competitions:index'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp['Location'])

    def test_post_competition_with_initial_room(self):
        self.client.force_login(self.alice)
        resp = self.client.post(
            reverse('competitions:competition_create'),
            {
                'open_room': 'on',
                'comp-title': 'GEMASTIK XVIII Web Dev',
                'comp-category': Competition.CATEGORY_TECH,
                'comp-organizer': 'Kemendikbud',
                'comp-description': 'National student IT competition.',
                'room-title': 'Tim Fasilkom - Cari Backend & UI/UX',
                'room-looking_for_roles': 'Backend Django, UI/UX Designer',
                'room-max_members': '3',
                'room-contact_info': 'Discord: @alice',
                'room-description': 'Looking for motivated teammates for GEMASTIK.',
            },
        )
        comp = Competition.objects.get(title='GEMASTIK XVIII Web Dev')
        room = TeamRoom.objects.get(competition=comp)
        self.assertRedirects(resp, reverse('competitions:room_detail', args=[room.pk]))
        self.assertEqual(comp.category, Competition.CATEGORY_TECH)
        self.assertEqual(room.creator, self.alice)
        self.assertEqual(room.accepted_count, 1)
        self.assertTrue(
            TeamMembership.objects.filter(
                room=room, user=self.alice, status=TeamMembership.STATUS_ACCEPTED
            ).exists()
        )

    def test_category_tag_filtering_and_htmx(self):
        tech_comp = Competition.objects.create(
            title='Compfest 17 Hackathon',
            category=Competition.CATEGORY_TECH,
            created_by=self.alice,
        )
        esports_comp = Competition.objects.create(
            title='UI Mobile Legends Cup',
            category=Competition.CATEGORY_ESPORTS,
            created_by=self.bob,
        )
        biz_comp = Competition.objects.create(
            title='National Business Case',
            category=Competition.CATEGORY_BUSINESS,
            created_by=self.alice,
        )
        sports_comp = Competition.objects.create(
            title='Inter-Faculty Futsal',
            category=Competition.CATEGORY_SPORTS,
            created_by=self.bob,
        )

        TeamRoom.objects.create(
            competition=tech_comp,
            creator=self.alice,
            title='Hackathon Squad',
            looking_for_roles='Fullstack Dev',
            description='Need React/Django dev',
            max_members=3,
        )
        TeamRoom.objects.create(
            competition=esports_comp,
            creator=self.bob,
            title='Mythic Glory MLBB',
            looking_for_roles='Roamer & Jungler',
            description='Looking for Roamer min Mythic',
            max_members=5,
        )
        TeamRoom.objects.create(
            competition=biz_comp,
            creator=self.alice,
            title='BizCase Trio',
            looking_for_roles='Finance Analyst',
            description='Deck & financial modeling',
            max_members=3,
        )
        TeamRoom.objects.create(
            competition=sports_comp,
            creator=self.bob,
            title='Fasilkom Futsal FC',
            looking_for_roles='Goalkeeper / Anchor',
            description='Practice twice a week',
            max_members=8,
        )

        self.client.force_login(self.carol)

        # Filter by E-Sports via HTMX
        resp = self.client.get(
            reverse('competitions:index'),
            {'category': Competition.CATEGORY_ESPORTS},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Mythic Glory MLBB')
        self.assertNotContains(resp, 'Hackathon Squad')
        self.assertNotContains(resp, 'BizCase Trio')
        self.assertNotContains(resp, 'Fasilkom Futsal FC')

        # Filter by Sports + search query
        resp_sports = self.client.get(
            reverse('competitions:index'),
            {'category': Competition.CATEGORY_SPORTS, 'q': 'Goalkeeper'},
        )
        self.assertEqual(resp_sports.status_code, 200)
        self.assertContains(resp_sports, 'Fasilkom Futsal FC')
        self.assertNotContains(resp_sports, 'Mythic Glory MLBB')

        # Competitions view filtered by Business
        resp_comp = self.client.get(
            reverse('competitions:index'),
            {'view': 'competitions', 'category': Competition.CATEGORY_BUSINESS},
        )
        self.assertEqual(resp_comp.status_code, 200)
        self.assertContains(resp_comp, 'National Business Case')
        self.assertNotContains(resp_comp, 'Compfest 17 Hackathon')

    def test_room_join_accept_full_and_leave_flow(self):
        comp = Competition.objects.create(
            title='UI Hackathon',
            category=Competition.CATEGORY_TECH,
            created_by=self.alice,
        )
        room = TeamRoom.objects.create(
            competition=comp,
            creator=self.alice,
            title='Duo Hackathon',
            looking_for_roles='Frontend Dev',
            description='Need 1 frontend partner',
            max_members=2,
        )
        TeamMembership.objects.create(
            room=room,
            user=self.alice,
            role_applied='Team Lead',
            status=TeamMembership.STATUS_ACCEPTED,
        )

        # Bob applies
        self.client.force_login(self.bob)
        self.client.post(
            reverse('competitions:room_apply', args=[room.pk]),
            {'role_applied': 'Frontend Dev', 'message': 'Experienced with Tailwind & HTMX'},
        )
        bob_membership = TeamMembership.objects.get(room=room, user=self.bob)
        self.assertEqual(bob_membership.status, TeamMembership.STATUS_PENDING)

        # Alice accepts Bob -> room becomes FULL (2/2)
        self.client.force_login(self.alice)
        self.client.post(
            reverse('competitions:membership_decide', args=[bob_membership.pk]),
            {'action': 'accept'},
        )
        room.refresh_from_db()
        bob_membership.refresh_from_db()
        self.assertEqual(bob_membership.status, TeamMembership.STATUS_ACCEPTED)
        self.assertEqual(room.status, TeamRoom.STATUS_FULL)

        # Carol cannot apply while room is FULL
        self.client.force_login(self.carol)
        self.client.post(
            reverse('competitions:room_apply', args=[room.pk]),
            {'role_applied': 'Designer', 'message': 'Can I join?'},
        )
        self.assertFalse(TeamMembership.objects.filter(room=room, user=self.carol).exists())

        # Bob leaves -> room reopens to OPEN
        self.client.force_login(self.bob)
        self.client.post(reverse('competitions:room_leave', args=[room.pk]))
        room.refresh_from_db()
        self.assertEqual(room.status, TeamRoom.STATUS_OPEN)
        self.assertEqual(room.accepted_count, 1)

    def test_authorization_prevents_editing_or_deleting_others_posts(self):
        comp = Competition.objects.create(
            title='Private Owner Comp',
            category=Competition.CATEGORY_TECH,
            created_by=self.alice,
        )
        room = TeamRoom.objects.create(
            competition=comp,
            creator=self.alice,
            title='Alice Room',
            looking_for_roles='Dev',
            description='Need dev',
            max_members=3,
        )

        self.client.force_login(self.bob)
        self.assertEqual(
            self.client.get(reverse('competitions:competition_update', args=[comp.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse('competitions:competition_delete', args=[comp.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse('competitions:room_update', args=[room.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse('competitions:room_delete', args=[room.pk])).status_code,
            403,
        )
