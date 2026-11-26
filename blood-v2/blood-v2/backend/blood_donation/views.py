from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.utils import timezone
import jwt
from django.conf import settings
from .models import Donor, Hospital, DonationSchedule, DonationRecord, BloodInventory, ActivityLog
from .authentication import _get_jwks_client
from .serializers import (
    UserRegistrationSerializer, UserSerializer, DonorProfileSerializer,
    DonorCreateUpdateSerializer, HospitalSerializer, DonationScheduleSerializer,
    DonationScheduleCreateSerializer, DonationRecordSerializer, LoginSerializer
)

User = get_user_model()


def _is_admin(user):
    """A user is an admin if they have the admin role or are a superuser."""
    return user.is_superuser or user.role == 'admin'


class RegisterView(generics.CreateAPIView):
    """User registration endpoint"""
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        # Create donor profile if role is donor
        # Donor profile will be created with default values, user can update later
        if user.role == 'donor':
            Donor.objects.get_or_create(user=user)
        
        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'user': UserSerializer(user).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)


def _token_response(user):
    """Build the standard login response with JWT tokens."""
    refresh = RefreshToken.for_user(user)
    return Response({
        'user': UserSerializer(user).data,
        'tokens': {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }
    }, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    """
    Login endpoint.

    `login_type` selects the account type:
      - 'donor'    : a normal donor account (must exist)
      - 'hospital' : a hospital account (must exist)
      - 'admin'    : an admin / superuser (separate admin login; still this endpoint)
    Admins are not allowed on the normal donor/hospital login.
    """
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.validated_data['user']

    login_type = (request.data.get('login_type') or 'donor').lower()
    is_admin = _is_admin(user)

    if login_type == 'admin':
        # Separate admin login: only admins / superusers
        if not is_admin:
            return Response({'error': 'Invalid admin credentials.'},
                            status=status.HTTP_403_FORBIDDEN)
        return _token_response(user)

    # Normal login is for donors and hospitals only; admins use admin login
    if is_admin:
        return Response({'error': 'Admins must use admin login.'},
                        status=status.HTTP_403_FORBIDDEN)

    if login_type == 'hospital':
        if user.role != 'hospital':
            return Response({'error': 'No hospital account found for these credentials.'},
                            status=status.HTTP_403_FORBIDDEN)
    else:  # donor
        if user.role != 'donor':
            return Response({'error': 'No donor account found for these credentials.'},
                            status=status.HTTP_403_FORBIDDEN)

    return _token_response(user)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def neon_login_view(request):
    """
    Neon Auth login endpoint.

    Frontend sends the Neon Auth JWT received from Neon Auth:
      POST /api/auth/neon/login/  { "token": "<neon_auth_jwt>" }

    The backend verifies the JWT against the Neon Auth JWKS, gets or creates
    the matching Django user, and returns the user data. The frontend stores
    the Neon Auth JWT and sends it as `Authorization: Bearer <jwt>` on every
    request; NeonAuthJWTAuthentication verifies it on each call.
    """
    token = request.data.get('token')
    if not token:
        return Response({'error': 'token is required'},
                        status=status.HTTP_400_BAD_REQUEST)

    issuer = settings.NEON_AUTH_ISSUER

    try:
        jwks_client = _get_jwks_client()
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=['RS256'],
            issuer=issuer,
            options={'require': ['exp', 'iss', 'sub']},
        )
    except jwt.ExpiredSignatureError:
        return Response({'error': 'Token has expired.'},
                        status=status.HTTP_401_UNAUTHORIZED)
    except jwt.InvalidIssuerError:
        return Response({'error': 'Invalid token issuer.'},
                        status=status.HTTP_401_UNAUTHORIZED)
    except jwt.InvalidTokenError as exc:
        return Response({'error': str(exc) or 'Invalid token.'},
                        status=status.HTTP_401_UNAUTHORIZED)
    except Exception:
        return Response({'error': 'Unable to verify token.'},
                        status=status.HTTP_401_UNAUTHORIZED)

    sub = payload.get('sub')
    email = payload.get('email') or ''
    if not sub:
        return Response({'error': 'Token has no subject (sub).'},
                        status=status.HTTP_401_UNAUTHORIZED)

    user, created = User.objects.get_or_create(
        username=sub,
        defaults={
            'email': email,
            'first_name': payload.get('given_name') or '',
            'last_name': payload.get('family_name') or '',
            'role': 'donor',
        },
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=['password'])

    updated = False
    if email and user.email != email:
        user.email = email
        updated = True
    if payload.get('given_name') and user.first_name != payload.get('given_name'):
        user.first_name = payload.get('given_name')
        updated = True
    if payload.get('family_name') and user.last_name != payload.get('family_name'):
        user.last_name = payload.get('family_name')
        updated = True
    if updated:
        user.save()

    return Response({
        'user': UserSerializer(user).data,
        'token': token,
    }, status=status.HTTP_200_OK)


class DonorProfileView(generics.RetrieveAPIView):
    """Get donor profile"""
    serializer_class = DonorProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        if user.role != 'donor':
            return Response({'error': 'User is not a donor'}, 
                          status=status.HTTP_403_FORBIDDEN)
        donor, created = Donor.objects.get_or_create(user=user)
        serializer = self.get_serializer(donor, context={'request': request})
        return Response(serializer.data)


class UpdateDonorProfileView(generics.UpdateAPIView):
    """Update donor profile"""
    serializer_class = DonorCreateUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        user = self.request.user
        if user.role != 'donor':
            raise permissions.PermissionDenied('User is not a donor')
        donor, created = Donor.objects.get_or_create(user=user)
        return donor
    
    def update(self, request, *args, **kwargs):
        user = request.user
        if user.role != 'donor':
            return Response({'error': 'User is not a donor'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        # Return full profile
        full_serializer = DonorProfileSerializer(instance, context={'request': request})
        return Response(full_serializer.data)


class DashboardStatsView(generics.RetrieveAPIView):
    """Get donor dashboard stats"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        if user.role != 'donor':
            return Response({'error': 'User is not a donor'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        donor, created = Donor.objects.get_or_create(user=user)
        donor_serializer = DonorProfileSerializer(donor, context={'request': request})
        
        # Get pending schedules count
        pending_schedules = DonationSchedule.objects.filter(
            donor=donor, status='pending'
        ).count()
        
        return Response({
            'donor': donor_serializer.data,
            'pending_schedules': pending_schedules,
        })


class ScheduleDonationView(generics.CreateAPIView):
    """Schedule a donation"""
    serializer_class = DonationScheduleCreateSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def create(self, request, *args, **kwargs):
        user = request.user
        if user.role != 'donor':
            return Response({'error': 'User is not a donor'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        donor, created = Donor.objects.get_or_create(user=user)
        
        # Eligibility check: inactive donors or those who donated < 8 weeks ago
        eligible, reason = donor.is_eligible()
        if not eligible:
            return Response({'error': f'You are not eligible to donate: {reason}'},
                            status=status.HTTP_403_FORBIDDEN)
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        schedule = serializer.save(donor=donor)
        response_serializer = DonationScheduleSerializer(schedule)
        
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class ListSchedulesView(generics.ListAPIView):
    """List donor's schedules"""
    serializer_class = DonationScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if _is_admin(user):
            return DonationSchedule.objects.all()
        elif user.role == 'donor':
            donor, created = Donor.objects.get_or_create(user=user)
            return DonationSchedule.objects.filter(donor=donor)
        return DonationSchedule.objects.none()


class ListHospitalsView(generics.ListAPIView):
    """List all hospitals"""
    queryset = Hospital.objects.all()
    serializer_class = HospitalSerializer
    permission_classes = [permissions.IsAuthenticated]


class HospitalDetailView(generics.RetrieveAPIView):
    """Get hospital details"""
    queryset = Hospital.objects.all()
    serializer_class = HospitalSerializer
    permission_classes = [permissions.IsAuthenticated]


# Admin Views
class AdminStatsView(generics.RetrieveAPIView):
    """Admin: Get overall statistics"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        if (not _is_admin(request.user)):
            return Response({'error': 'Only admins can access this'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        from django.db.models import Sum
        
        # Count statistics
        total_donors = Donor.objects.count()
        total_hospitals = Hospital.objects.count()
        total_donations = DonationSchedule.objects.filter(status='done').count()
        pending_schedules = DonationSchedule.objects.filter(status='pending').count()
        canceled_schedules = DonationSchedule.objects.filter(status='canceled').count()
        
        # Total lives saved
        total_lives_saved = Donor.objects.aggregate(total=Sum('lives_saved'))['total'] or 0
        
        # Total blood units
        total_blood_units = DonationRecord.objects.aggregate(total=Sum('blood_amount'))['total'] or 0
        
        return Response({
            'total_donors': total_donors,
            'total_hospitals': total_hospitals,
            'total_donations': total_donations,
            'pending_schedules': pending_schedules,
            'canceled_schedules': canceled_schedules,
            'total_lives_saved': total_lives_saved,
            'total_blood_units': float(total_blood_units),
        })


class AdminDonorsListView(generics.ListAPIView):
    """Admin: List all donors"""
    serializer_class = DonorProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        if not _is_admin(self.request.user):
            return Donor.objects.none()
        return Donor.objects.all().select_related('user')


class MarkScheduleDoneView(generics.UpdateAPIView):
    """Admin: Mark schedule as done"""
    queryset = DonationSchedule.objects.all()
    serializer_class = DonationScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def update(self, request, *args, **kwargs):
        if (not _is_admin(request.user)):
            return Response({'error': 'Only admins can perform this action'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        schedule = self.get_object()
        
        if schedule.status == 'done':
            return Response({'error': 'Schedule already marked as done'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        hospital_id = request.data.get('hospital_id')
        blood_amount = request.data.get('blood_amount', 1.0)

        # Validate blood amount
        try:
            from decimal import Decimal, InvalidOperation
            blood_amount = Decimal(str(blood_amount))
        except (InvalidOperation, ValueError, TypeError):
            return Response({'error': 'blood_amount must be a number'},
                          status=status.HTTP_400_BAD_REQUEST)
        if blood_amount <= 0:
            return Response({'error': 'blood_amount must be greater than 0'},
                          status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            schedule.status = 'done'
            schedule.save()
            
            # Create donation record
            hospital = None
            if hospital_id:
                hospital = get_object_or_404(Hospital, id=hospital_id)
            
            record = DonationRecord.objects.create(
                schedule=schedule,
                hospital=hospital,
                blood_amount=blood_amount
            )
            
            # Update donor stats + eligibility date
            donor = schedule.donor
            donor.total_donations += 1
            donor.last_donation_date = timezone.now()
            donor.save()
            
            # Update hospital stats if hospital is provided
            if hospital:
                hospital.total_blood_received += 1
                hospital.save()
                
                # Add blood to hospital inventory (donor's blood type)
                if donor.blood_type:
                    inventory, created = BloodInventory.objects.get_or_create(
                        hospital=hospital,
                        blood_type=donor.blood_type,
                        defaults={'units_available': 0}
                    )
                    inventory.units_available += int(blood_amount)
                    inventory.save()
            
            # Log activity
            ActivityLog.objects.create(
                admin_user=request.user,
                action='mark_done',
                target_type='schedule',
                target_id=schedule.id,
                details=f"Marked schedule #{schedule.id} as done for {donor.user.username}. Blood: {blood_amount} units."
            )
        
        response_serializer = DonationScheduleSerializer(schedule)
        return Response(response_serializer.data)


class MarkScheduleCanceledView(generics.UpdateAPIView):
    """Admin: Mark schedule as canceled"""
    queryset = DonationSchedule.objects.all()
    serializer_class = DonationScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def update(self, request, *args, **kwargs):
        if (not _is_admin(request.user)):
            return Response({'error': 'Only admins can perform this action'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        schedule = self.get_object()
        
        if schedule.status == 'done':
            return Response({'error': 'Cannot cancel a completed donation'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        schedule.status = 'canceled'
        schedule.save()
        
        ActivityLog.objects.create(
            admin_user=request.user,
            action='mark_canceled',
            target_type='schedule',
            target_id=schedule.id,
            details=f"Canceled schedule #{schedule.id} for {schedule.donor.user.username}."
        )
        
        response_serializer = DonationScheduleSerializer(schedule)
        return Response(response_serializer.data)


class UpdateLivesSavedView(generics.UpdateAPIView):
    """Admin: Update lives saved for a donation record"""
    queryset = DonationRecord.objects.all()
    serializer_class = DonationRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def update(self, request, *args, **kwargs):
        if (not _is_admin(request.user)):
            return Response({'error': 'Only admins can perform this action'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        record = self.get_object()
        lives_saved = request.data.get('lives_saved', 0)

        # Validate lives_saved is a positive integer
        try:
            lives_saved = int(lives_saved)
        except (ValueError, TypeError):
            return Response({'error': 'lives_saved must be an integer'},
                          status=status.HTTP_400_BAD_REQUEST)

        if lives_saved <= 0:
            return Response({'error': 'Lives saved must be greater than 0'},
                          status=status.HTTP_400_BAD_REQUEST)
        
        with transaction.atomic():
            # Update donor's lives saved
            donor = record.schedule.donor
            donor.lives_saved += lives_saved
            donor.save()
            
            # Update hospital's lives saved if hospital exists
            if record.hospital:
                record.hospital.total_lives_saved += lives_saved
                record.hospital.save()
            
            ActivityLog.objects.create(
                admin_user=request.user,
                action='update_lives',
                target_type='record',
                target_id=record.id,
                details=f"Added {lives_saved} lives saved to {donor.user.username}."
            )
        
        response_serializer = DonationRecordSerializer(record)
        return Response(response_serializer.data)


class AddHospitalView(generics.CreateAPIView):
    """Admin: Add a new hospital"""
    queryset = Hospital.objects.all()
    serializer_class = HospitalSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def create(self, request, *args, **kwargs):
        if (not _is_admin(request.user)):
            return Response({'error': 'Only admins can perform this action'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        response = super().create(request, *args, **kwargs)
        hospital = Hospital.objects.get(id=response.data['id'])
        ActivityLog.objects.create(
            admin_user=request.user,
            action='add_hospital',
            target_type='hospital',
            target_id=hospital.id,
            details=f"Added hospital '{hospital.name}' in {hospital.location}."
        )
        return response


class CreateHospitalAccountView(generics.UpdateAPIView):
    """Admin: create or reset a hospital login account for a hospital."""
    queryset = Hospital.objects.all()
    serializer_class = HospitalSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        if not _is_admin(request.user):
            return Response({'error': 'Only admins can perform this action'},
                          status=status.HTTP_403_FORBIDDEN)

        hospital = self.get_object()
        username = request.data.get('username')
        password = request.data.get('password')
        email = request.data.get('email', '')

        if not username or not password:
            return Response({'error': 'username and password are required'},
                          status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            if hospital.user_id:
                # Reset credentials on the existing hospital account
                user = hospital.user
                # Don't collide with another user's username
                if User.objects.filter(username=username).exclude(id=user.id).exists():
                    return Response({'error': 'Username already taken'},
                                  status=status.HTTP_400_BAD_REQUEST)
                user.username = username
                user.email = email
                user.set_password(password)
                user.role = 'hospital'
                user.is_active = True
                user.save()
            else:
                if User.objects.filter(username=username).exists():
                    return Response({'error': 'Username already taken'},
                                  status=status.HTTP_400_BAD_REQUEST)
                user = User.objects.create_user(
                    username=username, email=email, password=password, role='hospital'
                )
                hospital.user = user
                hospital.save()

            ActivityLog.objects.create(
                admin_user=request.user,
                action='create_hospital_account',
                target_type='hospital',
                target_id=hospital.id,
                details=f"Created/reset login account '{username}' for '{hospital.name}'."
            )

        return Response(self.get_serializer(hospital).data, status=status.HTTP_201_CREATED)


# ============================================
# Leaderboard View (NEW - Additive Feature)
# ============================================
class TopDonorsLeaderboardView(generics.ListAPIView):
    """
    Get top donors ranked by total donations.
    Returns donors sorted in descending order by total_donations.
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        # Get limit from query params, default to 10
        limit = request.query_params.get('limit', 10)
        try:
            limit = int(limit)
            limit = min(limit, 50)  # Cap at 50 to prevent abuse
        except ValueError:
            limit = 10
        
        # Get top donors sorted by total_donations descending
        top_donors = Donor.objects.filter(
            total_donations__gt=0  # Only donors who have donated
        ).select_related('user').order_by('-total_donations')[:limit]
        
        # Build response data
        leaderboard = []
        for rank, donor in enumerate(top_donors, start=1):
            leaderboard.append({
                'rank': rank,
                'id': donor.id,
                'name': f"{donor.user.first_name} {donor.user.last_name}".strip() or donor.user.username,
                'blood_type': donor.blood_type or 'N/A',
                'total_donations': donor.total_donations,
                'lives_saved': donor.lives_saved,
            })
        
        return Response({
            'leaderboard': leaderboard,
            'total_count': len(leaderboard),
        })


# ============================================
# FEATURE 4: Blood Inventory per Hospital
# ============================================
@api_view(['GET', 'POST'])
@permission_classes([permissions.IsAuthenticated])
def admin_inventory(request):
    """Admin: list blood stock for all hospitals, or set units for one type."""
    if not _is_admin(request.user):
        return Response({'error': 'Only admins can access this'},
                        status=status.HTTP_403_FORBIDDEN)

    if request.method == 'GET':
        items = BloodInventory.objects.select_related('hospital').all()
        data = [{
            'id': item.id,
            'hospital_id': item.hospital_id,
            'hospital_name': item.hospital.name,
            'blood_type': item.blood_type,
            'units_available': item.units_available,
            'low_stock': item.units_available < 5,
            'updated_at': item.updated_at,
        } for item in items]
        return Response({'inventory': data})

    # POST: create or update a hospital's blood type stock
    hospital_id = request.data.get('hospital_id')
    blood_type = request.data.get('blood_type')
    units = request.data.get('units_available')

    if not hospital_id or not blood_type or units is None:
        return Response({'error': 'hospital_id, blood_type and units_available are required'},
                        status=status.HTTP_400_BAD_REQUEST)

    hospital = get_object_or_404(Hospital, id=hospital_id)
    try:
        units = int(units)
    except (ValueError, TypeError):
        return Response({'error': 'units_available must be a whole number'},
                        status=status.HTTP_400_BAD_REQUEST)
    if units < 0:
        return Response({'error': 'units_available cannot be negative'},
                        status=status.HTTP_400_BAD_REQUEST)

    inventory, created = BloodInventory.objects.update_or_create(
        hospital=hospital, blood_type=blood_type,
        defaults={'units_available': units},
    )

    ActivityLog.objects.create(
        admin_user=request.user,
        action='update_inventory',
        target_type='inventory',
        target_id=inventory.id,
        details=f"Set {hospital.name} {blood_type} stock to {units} units."
    )

    return Response({
        'id': inventory.id,
        'hospital_id': hospital.id,
        'hospital_name': hospital.name,
        'blood_type': inventory.blood_type,
        'units_available': inventory.units_available,
        'low_stock': inventory.units_available < 5,
    }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


# ============================================
# FEATURE 6: Activity / Audit Log
# ============================================
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def admin_activity(request):
    """Admin: get the most recent admin actions."""
    if not _is_admin(request.user):
        return Response({'error': 'Only admins can access this'},
                        status=status.HTTP_403_FORBIDDEN)

    logs = ActivityLog.objects.select_related('admin_user').all()[:100]
    data = [{
        'id': log.id,
        'admin': log.admin_user.username if log.admin_user else 'Unknown',
        'action': log.get_action_display(),
        'target_type': log.target_type,
        'target_id': log.target_id,
        'details': log.details,
        'timestamp': log.timestamp,
    } for log in logs]
    return Response({'activity': data})


# ============================================
# FEATURE 8: Deactivate / Reactivate Donors
# ============================================
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def admin_toggle_donor(request, pk):
    """Admin: toggle a donor's active status (and their login account)."""
    if not _is_admin(request.user):
        return Response({'error': 'Only admins can access this'},
                        status=status.HTTP_403_FORBIDDEN)

    donor = get_object_or_404(Donor, id=pk)
    donor.is_active = not donor.is_active
    donor.save(update_fields=['is_active'])

    # Keep the login account in sync
    user = donor.user
    user.is_active = donor.is_active
    user.save(update_fields=['is_active'])

    eligible, reason = donor.is_eligible()
    ActivityLog.objects.create(
        admin_user=request.user,
        action='toggle_donor',
        target_type='donor',
        target_id=donor.id,
        details=f"{'Deactivated' if not donor.is_active else 'Reactivated'} donor {user.username}."
    )

    return Response({
        'id': donor.id,
        'username': user.username,
        'is_active': donor.is_active,
        'is_eligible': eligible,
        'eligibility_reason': reason,
    })


# ============================================
# FEATURE 9: Hospital Performance Ranking
# ============================================
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def admin_hospital_ranking(request):
    """Admin: hospitals ranked by blood received and lives saved."""
    if not _is_admin(request.user):
        return Response({'error': 'Only admins can access this'},
                        status=status.HTTP_403_FORBIDDEN)

    hospitals = Hospital.objects.all()
    ranking = []
    for hospital in hospitals:
        ranking.append({
            'id': hospital.id,
            'name': hospital.name,
            'location': hospital.location,
            'total_blood_received': hospital.total_blood_received,
            'total_lives_saved': hospital.total_lives_saved,
        })
    ranking.sort(key=lambda h: (-h['total_blood_received'], -h['total_lives_saved']))
    for i, item in enumerate(ranking, start=1):
        item['rank'] = i
    return Response({'ranking': ranking})


# ============================================
# FEATURE 7: Simple Analytics / Charts Data
# ============================================
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def admin_analytics(request):
    """Admin: numbers for simple charts (monthly donations, blood types, eligibility)."""
    if not _is_admin(request.user):
        return Response({'error': 'Only admins can access this'},
                        status=status.HTTP_403_FORBIDDEN)

    from django.db.models.functions import TruncMonth
    from django.db.models import Count

    # Donations grouped by month (based on when the record was created)
    monthly = (
        DonationRecord.objects
        .annotate(month=TruncMonth('donation_date'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )
    monthly_data = [{
        'month': item['month'].strftime('%Y-%m') if item['month'] else None,
        'donations': item['count'],
    } for item in monthly]

    # Donors per blood type
    blood_types = (
        Donor.objects.values('blood_type')
        .annotate(count=Count('id'))
        .order_by('blood_type')
    )
    blood_type_data = [{
        'blood_type': item['blood_type'] or 'Not set',
        'count': item['count'],
    } for item in blood_types]

    # Eligibility summary
    eligible_count = 0
    not_eligible_count = 0
    for donor in Donor.objects.all():
        ok, _ = donor.is_eligible()
        if ok:
            eligible_count += 1
        else:
            not_eligible_count += 1

    return Response({
        'monthly_donations': monthly_data,
        'blood_type_distribution': blood_type_data,
        'eligible_donors': eligible_count,
        'not_eligible_donors': not_eligible_count,
    })


