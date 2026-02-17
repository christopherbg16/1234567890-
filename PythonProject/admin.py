from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from models import db, User, Room, Reservation, Activity
from forms import RoomForm, ReservationForm
from datetime import datetime, timedelta
import base64
from functools import wraps

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admin only area.', 'danger')
            return redirect(url_for('user.dashboard'))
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


@admin_bp.route('/')
@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    # Get statistics
    total_users = User.query.count()
    total_rooms = Room.query.count()
    total_reservations = Reservation.query.count()

    # Calculate estimated revenue (simplified)
    revenue = 0
    for res in Reservation.query.all():
        revenue += res.room.price * res.nights

    # Get recent activities
    recent_activities = Activity.query.order_by(Activity.timestamp.desc()).limit(10).all()

    return render_template('admin/dashboard.html',
                           total_users=total_users,
                           total_rooms=total_rooms,
                           total_reservations=total_reservations,
                           revenue=revenue,
                           activities=recent_activities,
                           now=datetime.now())


@admin_bp.route('/accounts')
@login_required
@admin_required
def accounts():
    users = User.query.all()
    return render_template('admin/accounts.html', users=users, now=datetime.now())


@admin_bp.route('/accounts/create', methods=['POST'])
@login_required
@admin_required
def create_account():
    username = request.form.get('username')
    password = request.form.get('password')
    role = request.form.get('role', 'user')

    if not username or not password:
        flash('Username and password are required', 'danger')
        return redirect(url_for('admin.accounts'))

    if len(password) < 6:
        flash('Password must be at least 6 characters', 'danger')
        return redirect(url_for('admin.accounts'))

    # Check if username exists
    existing = User.query.filter_by(username=username).first()
    if existing:
        flash(f'Username "{username}" already exists', 'danger')
        return redirect(url_for('admin.accounts'))

    try:
        user = User(
            username=username,
            password_hash=generate_password_hash(password),
            role=role,
            is_admin=(role == 'admin'),
            created_at=datetime.now()
        )
        db.session.add(user)
        db.session.commit()

        log_activity(f"Admin '{current_user.username}' created user '{username}' as {role}")
        flash(f'User "{username}" created successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error creating user: {str(e)}', 'danger')

    return redirect(url_for('admin.accounts'))


@admin_bp.route('/accounts/delete/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_account(user_id):
    user = User.query.get_or_404(user_id)

    # Don't allow deleting yourself
    if user.id == current_user.id:
        flash('You cannot delete your own account', 'danger')
        return redirect(url_for('admin.accounts'))

    # Don't allow deleting the last admin
    if user.role == 'admin':
        admin_count = User.query.filter_by(role='admin').count()
        if admin_count <= 1:
            flash('Cannot delete the last admin account', 'danger')
            return redirect(url_for('admin.accounts'))

    try:
        username = user.username
        db.session.delete(user)
        db.session.commit()
        log_activity(f"Admin '{current_user.username}' deleted user '{username}'")
        flash(f'User "{username}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting user: {str(e)}', 'danger')

    return redirect(url_for('admin.accounts'))


@admin_bp.route('/rooms')
@login_required
@admin_required
def rooms():
    rooms = Room.query.all()
    return render_template('admin/rooms.html', rooms=rooms, now=datetime.now())


@admin_bp.route('/rooms/add', methods=['POST'])
@login_required
@admin_required
def add_room():
    number = request.form.get('number')
    price = request.form.get('price')
    room_type = request.form.get('type')
    beds = request.form.get('beds')
    jacuzzi = request.form.get('jacuzzi')

    try:
        room_number = int(number)
        room_price = float(price)

        # Check if room number exists
        existing = Room.query.filter_by(number=room_number).first()
        if existing:
            flash(f'Room #{room_number} already exists', 'danger')
            return redirect(url_for('admin.rooms'))

        # Create room based on type
        if room_type == 'Standard':
            room = Room(
                number=room_number,
                price=room_price,
                type='Standard',
                beds=int(beds) if beds else 0,
                jacuzzi=False
            )
        else:
            room = Room(
                number=room_number,
                price=room_price,
                type='Luxury',
                beds=None,
                jacuzzi=(jacuzzi == 'y')
            )

        db.session.add(room)
        db.session.commit()

        log_activity(f"Admin '{current_user.username}' added Room #{room_number} ({room_type})")
        flash(f'Room #{room_number} added successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error adding room: {str(e)}', 'danger')

    return redirect(url_for('admin.rooms'))


@admin_bp.route('/rooms/delete/<int:room_id>', methods=['POST'])
@login_required
@admin_required
def delete_room(room_id):
    room = Room.query.get_or_404(room_id)

    # Check if room has reservations
    if room.reservations:
        flash(f'Cannot delete Room #{room.number} because it has existing reservations', 'danger')
        return redirect(url_for('admin.rooms'))

    try:
        room_number = room.number
        db.session.delete(room)
        db.session.commit()
        log_activity(f"Admin '{current_user.username}' deleted Room #{room_number}")
        flash(f'Room #{room_number} deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting room: {str(e)}', 'danger')

    return redirect(url_for('admin.rooms'))


@admin_bp.route('/reservations')
@login_required
@admin_required
def reservations():
    reservations = Reservation.query.order_by(Reservation.start_date.desc()).all()
    rooms = Room.query.all()
    return render_template('admin/reservations.html',
                           reservations=reservations,
                           rooms=rooms,
                           now=datetime.now())


@admin_bp.route('/reservations/add', methods=['POST'])
@login_required
@admin_required
def add_reservation():
    room_id = request.form.get('room_id')
    guest = request.form.get('guest')
    start_date_str = request.form.get('start_date')
    nights = request.form.get('nights')

    try:
        room = Room.query.get_or_404(int(room_id))
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        nights_int = int(nights)

        # Check availability
        end_date = start_date + timedelta(days=nights_int)
        conflicting = Reservation.query.filter(
            Reservation.room_id == room.id,
            Reservation.start_date < end_date,
            (Reservation.start_date + timedelta(days=Reservation.nights)) > start_date
        ).first()

        if conflicting:
            flash(f'Room #{room.number} is not available for the selected dates', 'danger')
            return redirect(url_for('admin.reservations'))

        reservation = Reservation(
            room_id=room.id,
            guest=guest,
            start_date=start_date,
            nights=nights_int
        )

        db.session.add(reservation)
        db.session.commit()

        log_activity(f"Admin '{current_user.username}' created reservation for {guest} (Room #{room.number})")
        flash(f'Reservation created for {guest}!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error creating reservation: {str(e)}', 'danger')

    return redirect(url_for('admin.reservations'))


@admin_bp.route('/reservations/delete/<int:reservation_id>', methods=['POST'])
@login_required
@admin_required
def delete_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)

    try:
        guest = reservation.guest
        room_number = reservation.room.number
        db.session.delete(reservation)
        db.session.commit()
        log_activity(f"Admin '{current_user.username}' cancelled reservation for {guest} (Room #{room_number})")
        flash('Reservation deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting reservation: {str(e)}', 'danger')

    return redirect(url_for('admin.reservations'))


@admin_bp.route('/activities/clear', methods=['POST'])
@login_required
@admin_required
def clear_activities():
    try:
        Activity.query.delete()
        db.session.commit()
        log_activity(f"Admin '{current_user.username}' cleared activity log")
        flash('Activity log cleared!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error clearing activities: {str(e)}', 'danger')

    return redirect(url_for('admin.dashboard'))