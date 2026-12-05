import { defineConfig } from 'vitest/config';

// Lo carga «ng test» (runnerConfig: true en angular.json). La exportación de interfaz-2026-12-04-01 cayó una vez con
// «Worker exited unexpectedly» (un proceso de Vitest terminó sin fallar ninguna prueba) justo después de las pruebas de
// la API; procesos separados y como mucho dos a la vez reducen la memoria simultánea y evitan que se repita.
export default defineConfig({
  test: {
    pool: 'forks',
    maxWorkers: 2,
  },
});
