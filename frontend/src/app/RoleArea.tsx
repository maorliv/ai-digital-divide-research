import Container from '@mui/material/Container';
import Typography from '@mui/material/Typography';
import { Outlet } from 'react-router';

export function RoleArea() {
  return (
    <Container component="main" maxWidth="lg" sx={{ py: 4 }}>
      <Outlet />
    </Container>
  );
}

export function AreaHome({ title }: { title: string }) {
  return (
    <Typography variant="h1" component="h1">
      {title}
    </Typography>
  );
}

export function NotFound() {
  return (
    <Container component="main" maxWidth="lg" sx={{ py: 4 }}>
      <Typography variant="h1" component="h1">
        הדף לא נמצא
      </Typography>
    </Container>
  );
}
