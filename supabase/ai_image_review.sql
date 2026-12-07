-- Run once in Supabase Dashboard > SQL Editor after problem_images.sql.
alter table public.problems
  add column if not exists ai_review_status text not null default 'not_checked'
    check (ai_review_status in ('not_checked', 'verified', 'not_relevant', 'needs_review')),
  add column if not exists ai_review_reason text not null default '',
  add column if not exists ai_review_confidence numeric(4,3);

drop function if exists public.problem_with_counts();
create function public.problem_with_counts() returns table (
  id uuid, user_id uuid, user_name text, title text, description text, category text, status text,
  solve_method text, organization_id text, location text, division text, district text, admin_note text,
  image_path text, ai_review_status text, ai_review_reason text, ai_review_confidence numeric,
  created_at timestamptz, updated_at timestamptz, upvotes bigint, upvoted_by uuid[]
) language sql stable security definer set search_path = public as $$
  select p.id,p.user_id,pr.name,p.title,p.description,p.category,p.status,p.solve_method,p.organization_id,
    p.location,p.division,p.district,p.admin_note,p.image_path,p.ai_review_status,p.ai_review_reason,p.ai_review_confidence,
    p.created_at,p.updated_at,count(u.user_id),coalesce(array_agg(u.user_id) filter (where u.user_id is not null), '{}')
  from public.problems p join public.profiles pr on pr.id=p.user_id
  left join public.problem_upvotes u on u.problem_id=p.id
  group by p.id,pr.name;
$$;
grant execute on function public.problem_with_counts() to authenticated;

-- Refresh PostgREST's schema cache so the new columns are visible immediately.
notify pgrst, 'reload schema';
