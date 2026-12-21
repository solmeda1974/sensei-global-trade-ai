-- =====================================================================
-- Sensei Global Trade AI v1.0  |  UEES MINCD 500  |  Esquema Supabase
-- Ejecutar en Supabase > SQL Editor. Solo datos sinteticos en pruebas.
-- Ninguna credencial va en este archivo.
-- =====================================================================

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------
-- 1. Solicitudes de asesoria (escritura solo desde el servidor)
-- ---------------------------------------------------------------------
create table if not exists public.solicitudes (
  id_solicitud       uuid primary key default gen_random_uuid(),
  nombre             text not null
                       check (char_length(nombre) between 2 and 120),
  correo_electronico text not null
                       check (correo_electronico ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'),
  telefono           text
                       check (telefono is null or telefono ~ '^[0-9+() -]{7,20}$'),
  tipo_consulta      text not null
                       check (tipo_consulta in
                         ('importacion','exportacion','incoterms','clasificacion','otro')),
  descripcion        text not null
                       check (char_length(descripcion) between 10 and 1000),
  idioma             text not null default 'es'
                       check (idioma in ('es','en')),
  consentimiento     boolean not null
                       check (consentimiento = true),   -- la base rechaza filas sin consentimiento
  fecha_registro     timestamptz not null default now(),
  estado             text not null default 'recibida'
                       check (estado in ('recibida','en_revision','atendida','cerrada')),
  origen             text not null default 'web_chatbot'
);

-- RLS activado y SIN politicas para anon/authenticated = acceso denegado.
-- El servidor usa la clave de servicio (service_role), que omite RLS.
alter table public.solicitudes enable row level security;
revoke all on public.solicitudes from anon, authenticated;

-- ---------------------------------------------------------------------
-- 2. Parametros tributarios (el motor de calculo lee de aqui)
-- ---------------------------------------------------------------------
create table if not exists public.parametros_tributarios (
  id              serial primary key,
  codigo          text not null,
  pais            text not null check (pais in ('EC','US')),
  descripcion     text not null,
  tasa_pct        numeric(8,4),          -- porcentaje, p. ej. 15.0000
  minimo_usd      numeric(12,2),
  maximo_usd      numeric(12,2),
  vigente_desde   date not null,
  vigente_hasta   date,
  fuente          text not null,
  url_fuente      text not null,
  fecha_consulta  date not null,
  nota            text
);

alter table public.parametros_tributarios enable row level security;
revoke all on public.parametros_tributarios from anon, authenticated;

-- Semilla. Valores consultados el 2026-12-13 por busqueda web;
-- VERIFICAR cada fila contra la fuente oficial antes de la entrega.
insert into public.parametros_tributarios
  (codigo, pais, descripcion, tasa_pct, minimo_usd, maximo_usd,
   vigente_desde, fuente, url_fuente, fecha_consulta, nota)
values
  ('IVA', 'EC', 'Impuesto al Valor Agregado, tarifa general',
   15.0000, null, null, '2024-04-01',
   'SRI. Circular NAC-DGECCGC26-00000005 (2026): tarifa vigente 15 %',
   'https://www.primicias.ec/uploads/files/2026/04/03/NAC-DGECCGC26-00000005-1-.pdf',
   '2026-12-21',
   'La ley fija un rango de 13 a 15 %; solo un decreto la modifica. Base en importaciones: CIF + arancel + FODINFA (+ ICE).'),
  ('FODINFA', 'EC', 'Fondo de Desarrollo para la Infancia, sobre valor en aduana',
   0.5000, null, null, '2000-01-01',
   'eAduana (fuente secundaria; no se hallo texto oficial en linea; verificar con el SENAE)',
   'https://www.eaduana.com/legislacion-aduanera/tributos-al-comercio-exterior-ecuador',
   '2026-12-21',
   'Fecha de vigencia desde: PENDIENTE de verificar; valor provisional.'),
  ('MPF', 'US', 'Merchandise Processing Fee, entradas formales',
   0.3464, 34.58, 670.86, '2026-10-01',
   'CBP. Federal Register 2026-15530 (FY2027) y 19 CFR 24.23',
   'https://public-inspection.federalregister.gov/2026-15530.pdf',
   '2026-12-21',
   'Minimo y maximo ajustados por inflacion cada 1 de octubre.'),
  ('HMF', 'US', 'Harbor Maintenance Fee, solo carga por buque',
   0.1250, null, null, '1987-01-01',
   'eCFR. 19 CFR 24.24, tasa de mantenimiento portuario 0,125 %',
   'https://www.ecfr.gov/current/title-19/chapter-I/part-24/section-24.24',
   '2026-12-21',
   'No aplica a carga aerea ni terrestre. Fecha de vigencia desde: PENDIENTE de verificar.'),
  ('ARANCEL_DEMO_10', 'EC', 'Arancel ad valorem FICTICIO para ejemplos academicos',
   10.0000, null, null, '2026-12-13',
   'Ficticio, uso pedagogico',
   'https://example.invalid/ficticio',
   '2026-12-13',
   'No corresponde a ninguna partida real.');

-- Permisos minimos del rol del servidor (Supabase ya no los concede solo a tablas nuevas).
-- anon y authenticated siguen SIN acceso. Aplicado el 2026-12-15 tras el error 42501.
grant select, insert on public.solicitudes to service_role;
grant select on public.parametros_tributarios to service_role;

-- ---------------------------------------------------------------------
-- 3. Comprobaciones (ejecutar y capturar pantalla como evidencia)
-- ---------------------------------------------------------------------
-- a) Debe FALLAR por el CHECK de consentimiento:
--    insert into public.solicitudes (nombre, correo_electronico, tipo_consulta, descripcion, consentimiento)
--    values ('Prueba Sintetica', 'prueba@example.com', 'otro', 'Descripcion de prueba sintetica', false);
-- b) Debe FALLAR por el CHECK de correo:
--    insert into public.solicitudes (nombre, correo_electronico, tipo_consulta, descripcion, consentimiento)
--    values ('Prueba Sintetica', 'correo-invalido', 'otro', 'Descripcion de prueba sintetica', true);
-- c) Debe FUNCIONAR:
--    insert into public.solicitudes (nombre, correo_electronico, tipo_consulta, descripcion, consentimiento)
--    values ('Prueba Sintetica', 'prueba@example.com', 'otro', 'Descripcion de prueba sintetica', true)
--    returning id_solicitud;
-- d) Con la CLAVE PUBLICA (anon) desde la API REST, leer /rest/v1/solicitudes
--    debe devolver acceso denegado o vacio (prueba P12).
