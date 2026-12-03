import itertools
from django.test import TestCase
from django.contrib.auth import get_user_model
from accounts.models import UserProfile

User = get_user_model()
_user_seq = itertools.count(1)


class UserFactory:
    """Factory for creating test users without external factory_boy dependency."""
    @classmethod
    def create(cls, **kwargs):
        return cls(**kwargs)

    def __new__(cls, **kwargs):
        seq = next(_user_seq)
        username = kwargs.pop('username', f"user_{seq}")
        email = kwargs.pop('email', f"{username}@example.com")
        password = kwargs.pop('password', 'testpass123')
        first_name = kwargs.pop('first_name', f"User{seq}")
        last_name = kwargs.pop('last_name', 'Test')
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
            }
        )
        user.set_password(password)
        user.save()
        return user


class TeacherUserFactory:
    """Factory for teacher users without external factory_boy dependency."""
    @classmethod
    def create(cls, **kwargs):
        return cls(**kwargs)

    def __new__(cls, **kwargs):
        seq = next(_user_seq)
        username = kwargs.pop('username', f"teacher_{seq}")
        email = kwargs.pop('email', f"{username}@example.com")
        password = kwargs.pop('password', 'testpass123')
        first_name = kwargs.pop('first_name', f"Teacher{seq}")
        last_name = kwargs.pop('last_name', 'Test')
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
            }
        )
        user.set_password(password)
        user.save()
        UserProfile.objects.update_or_create(
            user=user,
            defaults={
                'user_type': 'teacher',
                'employee_id': f'EMP{user.id:04d}',
                'department': 'Computer Science'
            }
        )
        return user


class StudentUserFactory:
    """Factory for student users without external factory_boy dependency."""
    @classmethod
    def create(cls, **kwargs):
        return cls(**kwargs)

    def __new__(cls, **kwargs):
        seq = next(_user_seq)
        username = kwargs.pop('username', f"student_{seq}")
        email = kwargs.pop('email', f"{username}@example.com")
        password = kwargs.pop('password', 'testpass123')
        first_name = kwargs.pop('first_name', f"Student{seq}")
        last_name = kwargs.pop('last_name', 'Test')
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
            }
        )
        user.set_password(password)
        user.save()
        UserProfile.objects.update_or_create(
            user=user,
            defaults={
                'user_type': 'student',
                'student_id': f'STU{user.id:04d}',
                'grade': '10',
                'branch': 'Science'
            }
        )
        return user


class BaseTestCase(TestCase):
    """Base test case with common utilities"""

    @classmethod
    def setUpTestData(cls):
        """Set up data for the whole TestCase"""
        cls.teacher = TeacherUserFactory()
        cls.student = StudentUserFactory()

    def assertDictContainsSubset(self, subset, dictionary, msg=None):
        """Check if subset is contained in dictionary"""
        for key, value in subset.items():
            self.assertEqual(dictionary.get(key), value, msg)
