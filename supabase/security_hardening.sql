-- CIS demo: ajustes de segurança e desempenho aplicados ao projeto cis-demo.
-- Execute depois de schema.sql e transactions.sql.
-- Recria as políticas com auth.uid() avaliado uma vez por instrução.
-- A função de trigger não deve ser exposta como RPC a usuários autenticados.

drop policy if exists "usuario le apenas o proprio perfil" on public.app_perfis;
create policy "usuario le apenas o proprio perfil"
on public.app_perfis for select to authenticated
using (user_id = (select auth.uid()) and ativo = true);

drop policy if exists "caixa visivel ao dono ou admin" on public.caixa;
create policy "caixa visivel ao dono ou admin"
on public.caixa for select to authenticated
using (operador_id = (select auth.uid()) or public.usuario_admin());

drop policy if exists "operador abre proprio caixa" on public.caixa;
create policy "operador abre proprio caixa"
on public.caixa for insert to authenticated
with check (
  (public.usuario_operador() and operador_id = (select auth.uid()))
  or public.usuario_admin()
);

drop policy if exists "operador atualiza proprio caixa" on public.caixa;
create policy "operador atualiza proprio caixa"
on public.caixa for update to authenticated
using (operador_id = (select auth.uid()) or public.usuario_admin())
with check (operador_id = (select auth.uid()) or public.usuario_admin());

drop policy if exists "estoque do caixa ou admin" on public.estoque;
create policy "estoque do caixa ou admin"
on public.estoque for select to authenticated
using (
  public.usuario_admin()
  or exists (
    select 1 from public.caixa c
    where c.id = estoque.caixa_id
      and c.operador_id = (select auth.uid())
  )
);

-- Operador só insere estoque em caixa próprio ainda aberto.
drop policy if exists "estoque do caixa insert" on public.estoque;
create policy "estoque do caixa insert"
on public.estoque for insert to authenticated
with check (
  public.usuario_admin()
  or exists (
    select 1 from public.caixa c
    where c.id = estoque.caixa_id
      and c.operador_id = (select auth.uid())
      and c.hora_fechamento is null
  )
);

drop policy if exists "estoque do caixa update" on public.estoque;
create policy "estoque do caixa update"
on public.estoque for update to authenticated
using (
  public.usuario_admin()
  or exists (
    select 1 from public.caixa c
    where c.id = estoque.caixa_id
      and c.operador_id = (select auth.uid())
      and c.hora_fechamento is null
  )
)
with check (
  public.usuario_admin()
  or exists (
    select 1 from public.caixa c
    where c.id = estoque.caixa_id
      and c.operador_id = (select auth.uid())
      and c.hora_fechamento is null
  )
);

-- A função abaixo só é invocada pelo trigger de atualização do caixa.
revoke all on function public.validar_atualizacao_caixa() from public, anon, authenticated;

-- As RPCs financeiras permanecem executáveis por authenticated porque
-- verificam internamente public.usuario_admin() antes de qualquer alteração.
-- usuario_admin() e usuario_operador() são auxiliares das políticas RLS;
-- a exposição autenticada é intencional, embora o linter a sinalize.
