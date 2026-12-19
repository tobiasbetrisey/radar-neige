-- Radar neige : avis des skieurs (projet Supabase radar-neige, Zurich).
-- Un avis par station, par jour et par appareil. Les avis sont gardés : la note affichée est la
-- moyenne des 3 derniers jours, les commentaires et le bilan couvrent la saison (dès le 1er septembre).
-- Lecture et écriture publiques par la clé « anon » ; l'identifiant d'appareil n'est jamais lisible.
-- Un avis signalé 3 fois disparaît ; suppression définitive depuis le tableau de bord (Table Editor).

create or replace function public.jour_ch() returns date
language sql stable set search_path = '' as $$ select (now() at time zone 'Europe/Zurich')::date $$;

create or replace function public.saison_debut() returns date
language sql stable set search_path = '' as $$
  select make_date(extract(year from public.jour_ch())::int - case when extract(month from public.jour_ch()) >= 9 then 0 else 1 end, 9, 1)
$$;

create table if not exists public.avis (
  id bigint generated always as identity primary key,
  cree timestamptz not null default now(),
  jour date not null default public.jour_ch(),
  station text not null check (station ~ '^[a-z0-9][a-z0-9.-]{1,40}$'),
  appareil uuid not null,
  note smallint not null check (note between 1 and 5),
  piste text[] not null default '{}' check (piste <@ array['poudreuse','damee','dure','glacee','soupe','croutee']::text[]),
  horspiste text[] not null default '{}' check (horspiste <@ array['poudreuse','tracee','croutee','lourde','pas-teste']::text[]),
  attente text check (attente in ('aucune','courte','longue')),
  texte text check (char_length(texte) <= 280),
  pseudo text check (char_length(pseudo) between 1 and 24),
  utile integer not null default 0,
  signalements integer not null default 0,
  unique (station, jour, appareil)
);
create index if not exists avis_station_jour on public.avis (station, jour desc);

alter table public.avis enable row level security;

-- droits par colonne : on n'écrit que le contenu de l'avis, on ne lit jamais l'appareil
revoke all on public.avis from anon, authenticated;
grant select (id, cree, jour, station, note, piste, horspiste, attente, texte, pseudo, utile, signalements) on public.avis to anon, authenticated;
grant insert (station, appareil, note, piste, horspiste, attente, texte, pseudo) on public.avis to anon, authenticated;
grant usage on sequence public.avis_id_seq to anon, authenticated;

drop policy if exists "avis lisibles" on public.avis;
create policy "avis lisibles" on public.avis for select to anon, authenticated using (signalements < 3);
drop policy if exists "avis du jour" on public.avis;
create policy "avis du jour" on public.avis for insert to anon, authenticated
  with check (jour = public.jour_ch() and utile = 0 and signalements = 0);

-- « Utile » et « Signaler » : seulement +1, rien d'autre ne peut changer
create or replace function public.avis_utile(avis_id bigint) returns void
language sql security definer set search_path = '' as $$
  update public.avis set utile = utile + 1 where id = avis_id and signalements < 3
$$;
create or replace function public.avis_signaler(avis_id bigint) returns void
language sql security definer set search_path = '' as $$
  update public.avis set signalements = signalements + 1 where id = avis_id
$$;
revoke all on function public.avis_utile(bigint), public.avis_signaler(bigint) from public;
grant execute on function public.avis_utile(bigint), public.avis_signaler(bigint) to anon, authenticated;

-- résumé par station : 3 derniers jours (note affichée) et saison (bilan)
create or replace view public.avis_stats with (security_invoker = true) as
select station,
  count(*) filter (where jour > public.jour_ch() - 3) as n3,
  round(avg(note) filter (where jour > public.jour_ch() - 3), 1) as note3,
  count(*) filter (where jour = public.jour_ch()) as n0,
  count(*) as ns,
  round(avg(note), 1) as notes,
  count(distinct jour) filter (where 'poudreuse' = any(piste) or 'poudreuse' = any(horspiste)) as jours_poudreuse,
  max(cree) as dernier
from public.avis
where signalements < 3 and jour >= public.saison_debut()
group by station;
grant select on public.avis_stats to anon, authenticated;
