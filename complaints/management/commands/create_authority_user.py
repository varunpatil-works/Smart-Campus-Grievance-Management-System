
from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction


AUTHORITY_ROLES = [
    "Department HOD",
    "Hostel Superintendent",
    "Canteen Manager",
    "Maintenance Officer",
    "Librarian",
    "Transport Officer",
    "Grievance Officer",
    "Principal",
]

ACADEMIC_DEPARTMENTS = {
    "1": ("CSE", "Computer Science"),
    "2": ("ISE", "Information Science"),
    "3": ("ECE", "Electronics and Communication"),
    "4": ("ME", "Mechanical Engineering"),
    "5": ("CE", "Civil Engineering"),
}


class Command(BaseCommand):
    help = "Securely create a CampusVoice authority account."

    def handle(self, *args, **options):
        User = get_user_model()

        self.stdout.write(
            self.style.SUCCESS(
                "\n=== CampusVoice Authority Account Creation ===\n"
            )
        )

        # --------------------------------------------------
        # SELECT AUTHORITY ROLE
        # --------------------------------------------------

        self.stdout.write("Available authority roles:")

        for index, role in enumerate(AUTHORITY_ROLES, start=1):
            self.stdout.write(f"{index}. {role}")

        try:
            choice = int(input("\nSelect role number: ").strip())
        except ValueError:
            raise CommandError("Please enter a valid number.")

        if not 1 <= choice <= len(AUTHORITY_ROLES):
            raise CommandError("Invalid role selection.")

        role = AUTHORITY_ROLES[choice - 1]
        department = None

        # --------------------------------------------------
        # SELECT DEPARTMENT FOR HOD
        # --------------------------------------------------

        if role == "Department HOD":
            self.stdout.write("\nSelect HOD department:")

            for number, (code, name) in ACADEMIC_DEPARTMENTS.items():
                self.stdout.write(f"{number}. {code} - {name}")

            try:
                department_choice = input(
                    "\nSelect department number: "
                ).strip()
            except (EOFError, KeyboardInterrupt):
                raise CommandError("Department selection cancelled.")

            if department_choice not in ACADEMIC_DEPARTMENTS:
                raise CommandError("Invalid HOD department selection.")

            department = ACADEMIC_DEPARTMENTS[department_choice][0]

        # --------------------------------------------------
        # ENTER USERNAME
        # --------------------------------------------------

        username = input("\nEnter username: ").strip()

        if not username:
            raise CommandError("Username cannot be empty.")

        username_field = User._meta.get_field(User.USERNAME_FIELD)

        try:
            username = username_field.clean(username, None)
        except ValidationError as exc:
            raise CommandError(f"Invalid username: {exc}")

        if User.objects.filter(
            **{f"{User.USERNAME_FIELD}__iexact": username}
        ).exists():
            raise CommandError(
                "This username already exists. No account was changed."
            )

        # --------------------------------------------------
        # ENTER OFFICIAL EMAIL
        # --------------------------------------------------

        email = input("Enter official email: ").strip().lower()

        try:
            validate_email(email)
        except ValidationError:
            raise CommandError("Please enter a valid email address.")

        if User.objects.filter(email__iexact=email).exists():
            raise CommandError(
                "This email is already registered. No account was changed."
            )

        # --------------------------------------------------
        # VERIFY AUTHORITY GROUP
        # --------------------------------------------------

        group = Group.objects.filter(name=role).first()

        if group is None:
            raise CommandError(
                f"Authority group '{role}' does not exist. "
                "Run setup_authority_groups first."
            )

        # --------------------------------------------------
        # ENTER AND VALIDATE PASSWORD
        # --------------------------------------------------

        password = getpass("Enter password: ")
        confirm_password = getpass("Confirm password: ")

        if not password:
            raise CommandError("Password cannot be empty.")

        if password != confirm_password:
            raise CommandError("Passwords do not match.")

        user_for_validation = User(
            **{
                User.USERNAME_FIELD: username,
                "email": email,
            }
        )

        try:
            validate_password(password, user=user_for_validation)
        except ValidationError as exc:
            raise CommandError(
                "Password validation failed:\n"
                + "\n".join(exc.messages)
            )

        # --------------------------------------------------
        # CREATE ACCOUNT AND ASSIGN AUTHORITY GROUP
        # --------------------------------------------------

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    is_staff=True,
                    is_superuser=False,
                    is_active=True,
                )

                user.groups.add(group)

        except Exception as exc:
            raise CommandError(
                f"Account creation failed. No account was created: {exc}"
            ) from exc

        # --------------------------------------------------
        # DISPLAY ROUTING CONFIGURATION
        # --------------------------------------------------

        self.stdout.write("\n")

        self.stdout.write(
            self.style.SUCCESS("Authority account created successfully!")
        )

        self.stdout.write(f"Username: {user.username}")
        self.stdout.write(f"Email: {user.email}")
        self.stdout.write(f"Role: {role}")
        self.stdout.write(f"Staff access: {user.is_staff}")
        self.stdout.write(f"Superuser access: {user.is_superuser}")
        self.stdout.write("Password: [hidden]")

        self.stdout.write("\n--- MANUAL ROUTING CONFIGURATION ---")

        if role == "Department HOD":
            self.stdout.write(
                "\nUpdate this entry in campusresolve/settings.py:"
            )
            self.stdout.write(
                f'CAMPUS_ACADEMIC_USERS["{department}"] = "{username}"'
            )
        elif role == "Principal":
            self.stdout.write(
                "\nUpdate this entry in campusresolve/settings.py:"
            )
            self.stdout.write(
                f'CAMPUS_ESCALATION_USERNAME = "{username}"'
            )
        else:
            category_mapping = {
                "Hostel Superintendent": "hostel",
                "Canteen Manager": "canteen",
                "Maintenance Officer": "infrastructure",
                "Librarian": "library",
                "Transport Officer": "transport",
                "Grievance Officer": "other",
            }

            category = category_mapping[role]

            self.stdout.write(
                "\nUpdate this entry in campusresolve/settings.py:"
            )
            self.stdout.write(
                f'CAMPUS_AUTHORITY_USERS["{category}"] = "{username}"'
            )

        self.stdout.write(
            "\nThe settings.py file has NOT been modified automatically."
        )
