import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () => import('./features/mapa/mapa').then((m) => m.MapaComponent),
  },
  {
    path: '**',
    redirectTo: '',
  },
];
