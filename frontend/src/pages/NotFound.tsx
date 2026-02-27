import { Link } from 'wouter';

function NotFound() {
  return (
    <div style={{ 
      display: 'flex', 
      flexDirection: 'column', 
      alignItems: 'center', 
      justifyContent: 'center',
      minHeight: '60vh',
      textAlign: 'center',
      padding: '2rem'
    }}>
      <h1 style={{ fontSize: '4rem', marginBottom: '1rem' }}>404</h1>
      <p style={{ fontSize: '1.25rem', marginBottom: '2rem', opacity: 0.7 }}>
        Page not found
      </p>
      <Link href="/">
        <a style={{
          padding: '0.75rem 1.5rem',
          background: 'var(--accent, #6366f1)',
          color: 'white',
          borderRadius: '0.5rem',
          textDecoration: 'none',
          fontWeight: 500
        }}>
          Go Home
        </a>
      </Link>
    </div>
  );
}

export default NotFound;
