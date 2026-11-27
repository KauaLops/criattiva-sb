# Como contribuir com a Criattiva.sb

Este guia organiza o trabalho de Kauã e Rafael no repositório. Cada integrante deve registrar as alterações que realmente realizou usando a própria conta do GitHub. Não use a conta ou o e-mail de outra pessoa para atribuir autoria.

## Preparar o projeto

1. Clone o repositório e crie sua branch a partir de `main`:

   ```bash
   git clone https://github.com/KauaLops/criattiva-sb.git
   cd criattiva-sb
   git switch -c feat/resumo-da-tarefa
   ```

2. Configure o ambiente conforme o [README](README.md). Mantenha `.env`, senhas, chaves, backups e dados pessoais fora dos commits.

3. Antes de começar e antes de enviar as alterações, confira o estado da sua cópia:

   ```bash
   git status
   git pull --ff-only origin main
   ```

## Registrar uma alteração

1. Faça uma mudança relacionada a uma tarefa, requisito funcional (RF), requisito não funcional (RNF) ou caso de uso.
2. Revise os arquivos alterados com `git diff` e confirme que nenhum segredo ou arquivo local foi incluído.
3. Adicione somente os arquivos dessa tarefa e use uma mensagem curta que descreva o que mudou:

   ```bash
   git add caminho/do/arquivo
   git commit -m "docs: descreve a tarefa realizada"
   git push -u origin feat/resumo-da-tarefa
   ```

4. Abra um pull request para `main`, associe-o ao cartão do backlog e descreva como a alteração atende aos critérios de aceite.

Use mensagens verdadeiras e datas reais. Evite commits vazios, alterações sem relação com a tarefa, datas retroativas e commits em nome de outro integrante. Cada pessoa deve verificar `git config user.name` e `git config user.email` na própria máquina antes de registrar trabalho.

## Convidar um colaborador e consultar o histórico

O responsável pelo repositório pode abrir **Settings → Collaborators → Add people**, pesquisar pelo usuário GitHub da pessoa e enviar o convite. O colaborador precisa aceitá-lo antes de enviar alterações. Não compartilhem senhas nem usem a conta de outra pessoa.

Qualquer pessoa pode consultar os commits deste repositório em [github.com/KauaLops/criattiva-sb/commits/main](https://github.com/KauaLops/criattiva-sb/commits/main). No terminal, use `git log --oneline --graph` para ver o histórico da cópia local.

## Tipos de mensagem sugeridos

- `feat:` para uma funcionalidade nova.
- `fix:` para a correção de um defeito.
- `docs:` para documentação.
- `chore:` para organização e manutenção do projeto.

Exemplo: `feat: valida a disponibilidade do banco de dados`.
