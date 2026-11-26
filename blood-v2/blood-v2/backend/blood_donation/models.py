from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class User(AbstractUser):
    """Custom user model with role field"""
    ROLE_CHOICES = [
        ('donor', 'Donor'),
        ('admin', 'Admin'),
        ('hospital', 'Hospital'),
    ]
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='donor')
    
    def __str__(self):
        return self.username


class Donor(models.Model):
    """Donor profile model"""
    BLOOD_TYPE_CHOICES = [
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
        ('unknown', 'Yet Not Know'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='donor_profile')
    age = models.IntegerField(validators=[MinValueValidator(18), MaxValueValidator(60)], null=True, blank=True)
    weight = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(50)], help_text='Weight in kg (minimum 50 kg)'
    )
    phone = models.CharField(max_length=20, blank=True, default='')
    location = models.CharField(max_length=255, blank=True, default='')
    blood_type = models.CharField(max_length=7, choices=BLOOD_TYPE_CHOICES, blank=True, null=True)
    health_info = models.TextField(blank=True, null=True)
    profile_image = models.ImageField(upload_to='donor_profiles/', blank=True, null=True)
    total_donations = models.IntegerField(default=0)
    lives_saved = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    last_donation_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.username} - Donor"
    
    def is_eligible(self):
        """A donor is eligible if active and last donation was 8+ weeks ago (or never donated)."""
        if not self.is_active:
            return False, 'Account is deactivated.'
        if not self.last_donation_date:
            return True, 'Eligible.'
        from django.utils import timezone
        from datetime import timedelta
        if timezone.now() - self.last_donation_date < timedelta(weeks=8):
            return False, 'Must wait 8 weeks between donations.'
        return True, 'Eligible.'
    
    class Meta:
        verbose_name = "Donor"
        verbose_name_plural = "Donors"
        ordering = ['id']


class Hospital(models.Model):
    """Hospital model"""
    name = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    total_blood_received = models.IntegerField(default=0)
    total_lives_saved = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Optional login account for this hospital (role='hospital')
    user = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='hospital'
    )

    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = "Hospital"
        verbose_name_plural = "Hospitals"
        ordering = ['name']


class DonationSchedule(models.Model):
    """Donation schedule model"""
    DONATION_TYPE_CHOICES = [
        ('station', 'Come to Station'),
        ('home', 'Come to Me'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('done', 'Done'),
        ('canceled', 'Canceled'),
    ]
    
    donor = models.ForeignKey(Donor, on_delete=models.CASCADE, related_name='schedules')
    preferred_hospital = models.ForeignKey(Hospital, on_delete=models.SET_NULL, null=True, blank=True, related_name='scheduled_donations')
    scheduled_date = models.DateTimeField()
    donation_type = models.CharField(max_length=10, choices=DONATION_TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.donor.user.username} - {self.scheduled_date.strftime('%Y-%m-%d %H:%M')}"
    
    class Meta:
        verbose_name = "Donation Schedule"
        verbose_name_plural = "Donation Schedules"
        ordering = ['-scheduled_date']


class DonationRecord(models.Model):
    """Donation record model for completed donations"""
    schedule = models.OneToOneField(DonationSchedule, on_delete=models.CASCADE, related_name='record')
    hospital = models.ForeignKey(Hospital, on_delete=models.SET_NULL, null=True, blank=True, related_name='donations')
    donation_date = models.DateTimeField(auto_now_add=True)
    blood_amount = models.DecimalField(max_digits=5, decimal_places=2, default=1.0)  # in units (typically 1 unit = 450ml)
    
    def __str__(self):
        return f"{self.schedule.donor.user.username} - {self.donation_date.strftime('%Y-%m-%d')}"
    
    class Meta:
        verbose_name = "Donation Record"
        verbose_name_plural = "Donation Records"
        ordering = ['-donation_date']


class BloodInventory(models.Model):
    """Blood stock available at each hospital, per blood type."""
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE, related_name='blood_inventory')
    blood_type = models.CharField(max_length=7, choices=Donor.BLOOD_TYPE_CHOICES)
    units_available = models.IntegerField(default=0)  # 1 unit = 450ml
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('hospital', 'blood_type')
        verbose_name = "Blood Inventory"
        verbose_name_plural = "Blood Inventories"

    def __str__(self):
        return f"{self.hospital.name} - {self.blood_type}: {self.units_available} units"


class ActivityLog(models.Model):
    """Records admin actions for auditing."""
    ACTION_CHOICES = [
        ('mark_done', 'Mark Donation Done'),
        ('mark_canceled', 'Mark Donation Canceled'),
        ('update_lives', 'Update Lives Saved'),
        ('add_hospital', 'Add Hospital'),
        ('create_hospital_account', 'Create Hospital Account'),
        ('toggle_donor', 'Toggle Donor Active Status'),
        ('update_inventory', 'Update Blood Inventory'),
    ]

    admin_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity_logs')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    target_type = models.CharField(max_length=50, blank=True, default='')  # e.g. 'schedule', 'donor', 'hospital'
    target_id = models.IntegerField(null=True, blank=True)
    details = models.TextField(blank=True, default='')
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "Activity Log"
        verbose_name_plural = "Activity Logs"

    def __str__(self):
        return f"{self.admin_user} - {self.action} - {self.timestamp}"

