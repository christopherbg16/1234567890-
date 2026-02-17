from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Room, Reservation, Activity
from forms import ProfileForm, SearchRoomsForm
from datetime import datetime, timedelta
import base64
from functools import wraps

user_bp = Blueprint('user', __name__, url_prefix='/user')


def user_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)

    return decorated_function


def log_activity(activity_text):
    """Log activity to database"""
    try:
        activity = Activity(
            activity=f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {activity_text}",
            timestamp=datetime.now()
        )
        db.session.add(activity)
        db.session.commit()
    except:
        db.session.rollback()


@user_bp.route('/')
@user_bp.route('/dashboard')
@login_required
@user_required
def dashboard():
    # Redirect admin to admin dashboard
    if current_user.role == 'admin':
        return redirect(url_for('admin.dashboard'))

    # Get user statistics
    total_bookings = Reservation.query.filter_by(guest=current_user.username).count()

    # Get upcoming bookings
    today = datetime.now().date()
    upcoming = Reservation.query.filter(
        Reservation.guest == current_user.username,
        Reservation.start_date >= today
    ).order_by(Reservation.start_date).limit(5).all()

    # Get past bookings
    past = Reservation.query.filter(
        Reservation.guest == current_user.username,
        Reservation.start_date < today
    ).order_by(Reservation.start_date.desc()).limit(5).all()

    return render_template('user/dashboard.html',
                           total_bookings=total_bookings,
                           upcoming=upcoming,
                           past=past,
                           now=datetime.now())


@user_bp.route('/browse')
@login_required
@user_required
def browse_rooms():
    form = SearchRoomsForm()
    return render_template('user/browse_rooms.html', form=form, now=datetime.now())


@user_bp.route('/api/available-rooms', methods=['POST'])
@login_required
@user_required
def available_rooms():
    data = request.get_json()
    start_date_str = data.get('start_date')
    nights = int(data.get('nights', 1))

    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = start_date + timedelta(days=nights)

        # Get all rooms
        all_rooms = Room.query.all()

        # Get rooms with conflicting reservations
        conflicting_room_ids = db.session.query(Reservation.room_id).filter(
            Reservation.start_date < end_date,
            (Reservation.start_date + timedelta(days=Reservation.nights)) > start_date
        ).distinct().all()

        conflicting_ids = [r[0] for r in conflicting_room_ids]

        # Filter available rooms
        available_rooms = [room for room in all_rooms if room.id not in conflicting_ids]

        # Convert to JSON
        rooms_data = []
        for room in available_rooms:
            room_dict = room.to_dict()
            if room.image_data:
                room_dict['image'] = base64.b64encode(room.image_data).decode('utf-8')
            rooms_data.append(room_dict)

        return jsonify({'success': True, 'rooms': rooms_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@user_bp.route('/book', methods=['POST'])
@login_required
@user_required
def book_room():
    data = request.get_json()
    room_id = data.get('room_id')
    guest = current_user.username
    start_date_str = data.get('start_date')
    nights = int(data.get('nights', 1))

    try:
        room = Room.query.get_or_404(int(room_id))
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = start_date + timedelta(days=nights)

        # Check availability again
        conflicting = Reservation.query.filter(
            Reservation.room_id == room.id,
            Reservation.start_date < end_date,
            (Reservation.start_date + timedelta(days=Reservation.nights)) > start_date
        ).first()

        if conflicting:
            return jsonify({'success': False, 'error': 'Room is no longer available'})

        # Create reservation
        reservation = Reservation(
            room_id=room.id,
            guest=guest,
            user_id=current_user.id,
            start_date=start_date,
            nights=nights
        )

        db.session.add(reservation)
        db.session.commit()

        log_activity(f"Room #{room.number} booked by {guest} for {nights} nights")

        return jsonify({
            'success': True,
            'message': f'Booking confirmed for Room #{room.number}!',
            'reservation_id': reservation.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})


@user_bp.route('/my-reservations')
@login_required
@user_required
def my_reservations():
    today = datetime.now().date()

    upcoming = Reservation.query.filter(
        Reservation.guest == current_user.username,
        Reservation.start_date >= today
    ).order_by(Reservation.start_date).all()

    past = Reservation.query.filter(
        Reservation.guest == current_user.username,
        Reservation.start_date < today
    ).order_by(Reservation.start_date.desc()).all()

    return render_template('user/my_reservations.html',
                           upcoming=upcoming,
                           past=past,
                           now=datetime.now())


@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@user_required
def profile():
    form = ProfileForm()

    # Pre-populate form with current data
    if request.method == 'GET':
        form.email.data = current_user.email
        form.phone.data = current_user.phone

    if form.validate_on_submit():
        changes_made = False

        # Check current password if any changes are being made
        if form.current_password.data:
            if not check_password_hash(current_user.password_hash, form.current_password.data):
                flash('Current password is incorrect', 'danger')
                return render_template('user/profile.html', form=form, user=current_user, now=datetime.now())

            # Update password if provided
            if form.new_password.data:
                current_user.password_hash = generate_password_hash(form.new_password.data)
                changes_made = True
                log_activity(f"User '{current_user.username}' changed password")

        # Update email
        if form.email.data != current_user.email:
            current_user.email = form.email.data if form.email.data else None
            changes_made = True

        # Update phone
        if form.phone.data != current_user.phone:
            current_user.phone = form.phone.data if form.phone.data else None
            changes_made = True

        # Update profile image
        if form.profile_image.data:
            image_data = form.profile_image.data.read()
            current_user.profile_image = image_data
            changes_made = True
            log_activity(f"User '{current_user.username}' updated profile photo")

        if changes_made:
            try:
                db.session.commit()
                flash('Profile updated successfully!', 'success')
            except Exception as e:
                db.session.rollback()
                flash(f'Error updating profile: {str(e)}', 'danger')
        else:
            flash('No changes were made', 'info')

        return redirect(url_for('user.profile'))

    return render_template('user/profile.html', form=form, user=current_user, now=datetime.now())


@user_bp.route('/profile/image')
@login_required
@user_required
def profile_image():
    if current_user.profile_image:
        return base64.b64encode(current_user.profile_image).decode('utf-8')
    return ''


@user_bp.route('/profile/remove-image', methods=['POST'])
@login_required
@user_required
def remove_profile_image():
    current_user.profile_image = None
    try:
        db.session.commit()
        log_activity(f"User '{current_user.username}' removed profile photo")
        flash('Profile photo removed successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error removing photo: {str(e)}', 'danger')

    return redirect(url_for('user.profile'))


@user_bp.route('/cancel-reservation/<int:reservation_id>', methods=['POST'])
@login_required
@user_required
def cancel_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)

    # Ensure user owns this reservation
    if reservation.guest != current_user.username:
        flash('You do not have permission to cancel this reservation', 'danger')
        return redirect(url_for('user.my_reservations'))

    try:
        room_number = reservation.room.number
        db.session.delete(reservation)
        db.session.commit()
        log_activity(f"User '{current_user.username}' cancelled reservation for Room #{room_number}")
        flash('Reservation cancelled successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error cancelling reservation: {str(e)}', 'danger')

    return redirect(url_for('user.my_reservations'))