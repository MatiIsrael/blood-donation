import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import './Navbar.css';

const Navbar = () => {
  const { logout, isAuthenticated, user, isAdmin } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  return (
    <nav className="navbar">
      <div className="navbar-container">
        <div className="navbar-logo">
          <Link to={isAdmin ? '/admin' : '/dashboard'}>Blood Donation</Link>
        </div>
        <div className="navbar-links">
          {isAuthenticated && user?.role === 'donor' && (
            <>
              <Link to="/dashboard">Dashboard</Link>
              <Link to="/donate">Donate</Link>
              <Link to="/hospitals">Hospitals</Link>
            </>
          )}
          {isAuthenticated && user?.role === 'hospital' && (
            <Link to="/hospitals">Hospitals</Link>
          )}
          {/* Admin entry is admin-only; donors and hospitals never see it here */}
          {isAdmin && (
            <Link to="/admin" className="admin-link">Admin</Link>
          )}
          {isAuthenticated ? (
            <button onClick={handleLogout} className="logout-btn">
              Logout
            </button>
          ) : (
            <Link to="/login" className="logout-btn">Login</Link>
          )}
        </div>
      </div>
    </nav>
  );
};

export default Navbar;

