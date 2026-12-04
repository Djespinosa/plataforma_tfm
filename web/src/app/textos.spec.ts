import { CODIGO, NOTA, cadenas, problemas } from './pruebas/vocabulario';
import { TEXTOS, nombreModelo, textoValoresRetiro, tituloRuta } from './textos';

describe('textos', () => {
  it('ningún texto propio usa el vocabulario prohibido ni códigos de decisión', () => {
    const valores = [...cadenas(TEXTOS), nombreModelo('rl'), nombreModelo('desconocido'), tituloRuta('x'),
      textoValoresRetiro('x', ['a'], 1, false), textoValoresRetiro('x', ['a', 'b'], 30, true)];
    expect(valores.length).toBeGreaterThan(30);
    expect(valores.flatMap(problemas)).toEqual([]);
  });

  it('el detector encuentra los prohibidos, salvo en la nota fija de causalidad', () => {
    expect(problemas('Riesgo alto debido a las conexiones (D41).')).toEqual([
      '«debido a» en: Riesgo alto debido a las conexiones (D41).',
      'código en: Riesgo alto debido a las conexiones (D41).',
    ]);
    expect(problemas(NOTA)).toEqual([]);
    expect(problemas(`${NOTA} La causa es otra.`)).toHaveLength(1);
    expect('P-18'.match(CODIGO)).toEqual(['P-18']);
  });

  it('los valores de la columna del retiro cuentan el vacío y marcan los que no se listan (B4)', () => {
    expect(textoValoresRetiro('se_retiro', ['Sí', 'No', 'Aplazado'], 3, true)).toBe(
      'La columna «se_retiro» tiene 4 valores distintos (Sí, No, Aplazado, vacío). Elija abajo cuál significa que ' +
        'el estudiante se retiró.');
    expect(textoValoresRetiro('y', ['a', 'b'], 30, false)).toContain('tiene 30 valores distintos (a, b, …).');
    expect(textoValoresRetiro('y', ['a'], 1, false)).toContain('tiene 1 valor distinto (a).');
  });
});
