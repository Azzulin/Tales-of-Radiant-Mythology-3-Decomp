# Decompilação com LLM local, auditada pelo Claude

**Em uma frase:** o modelo local propõe, o compilador prova, o Claude audita.

Numa decomp *matching* o resultado tem um juiz objetivo: o binário sai idêntico ao original ou não sai.
Por isso o trabalho caro, que é tentar e errar até casar, pode ficar com um modelo que roda de graça na
própria máquina, em laço com o compilador da Sony. O Claude, que é pago, entra em dois momentos:
- quando a máquina já provou que o candidato casa, para revisar umas 10 a 30 linhas de C;
- quando o candidato chegou perto e falta pouco.

## Quem faz o quê

| Etapa | Quem | Custo | Como |
|---|---|---|---|
| 1. Escolher as funções | máquina | nenhum | `tools/llm_decomp.py fila` |
| 2. Propor C++ e corrigir pela diferença | LLM local | CPU, sem pagar nada | `tools/llm_decomp.py rodar --aplicar` |
| 3. Provar que casa | psp-gcc 1.7.1 + comparação | nenhum | dentro do laço, a cada tentativa |
| 4. Auditoria mecânica | máquina | nenhum | `tools/llm_audit.py --todos` |
| 5. Revisão e integração | Claude | tokens, poucos por função | a lista da seção 6; `tools/llm_integrate.py` para os sem tipo |
| 6. Prova final | build | nenhum | `configure.py` + `ninja` → `OK`, objdiff |

Nenhum candidato entra no build sem passar pelas etapas 4, 5 e 6. O laço grava só em
`experiments/llm/`, que fica fora do git porque os prompts contêm o asm do jogo.

## 1. Preparação (uma vez)

Tudo roda no WSL, a partir de `rm3-decomp/`, com o venv do projeto (`~/rm3-venv`, que já tem
`rabbitizer` e `m2c`).

- **Servidor do modelo.** O Ollama já está instalado no WSL desta máquina e roda como serviço
  (`systemctl is-active ollama`). Também servem o llama.cpp (`llama-server`) e o LM Studio: use
  `--api openai --url http://<host>:<porta>`.
- **Modelo.** Qualquer um: escolha pelo `banco` (seção 2), não pela fama.
  `ollama pull <modelo>` baixa, `ollama rm <modelo>` apaga.
- **Esta máquina não tem GPU dedicada** (Intel UHD 770; i7-12700 com 20 threads; 32 GB de RAM, dos
  quais o WSL vê 15 GB). O modelo roda na CPU, e isso decide a escolha:
  - um modelo denso de 14B a 4 bits ocupa uns 9 GB e cabe;
  - modelos MoE com poucos parâmetros ativos (por exemplo um coder 30B-A3B) são bem mais rápidos na
    CPU, mas ocupam uns 19 GB, mais 1 a 2 GB de cache de contexto. Para eles o WSL precisa de mais
    memória: criar `%UserProfile%\.wslconfig` com

    ```
    [wsl2]
    memory=24GB
    ```

    e rodar `wsl --shutdown`, o que fecha tudo o que estiver aberto no WSL. Ficam 8 GB para o Windows.
    Desde 14/12/2026 esta máquina usa essa configuração.

## 2. Medir o modelo antes de usar (`banco`)

```
~/rm3-venv/bin/python tools/llm_decomp.py banco --modelo <modelo>              # mostra o prompt
~/rm3-venv/bin/python tools/llm_decomp.py banco --modelo <modelo> --aplicar    # mede
~/rm3-venv/bin/python tools/llm_decomp.py banco 0x0880B5FC 0x0881B514 --modelo <modelo> --aplicar
```

- **Em quais funções.** O `banco` roda o laço nas funções do jogo que já casaram, as de nome `func_X`.
  Ficam de fora o construtor e os inicializadores estáticos com o `_GLOBAL__I_`/`_GLOBAL__D_` deles.
  Com endereços, roda só nessas.
- **O que o modelo não vê.** Do prompt de cada uma sai o exemplo com a própria resposta. Saem também os
  tipos e as declarações dos cabeçalhos, que entregariam a resposta.
- **Onde fica.** `--rotulo v2` grava numa pasta separada, para comparar versões do prompt. O resultado
  fica em `experiments/llm/banco/<modelo>[_<rótulo>]/resumo.csv`.
- **Comparar só o comparável.** O banco cresce a cada função que entra no build. Para comparar duas
  versões, use as funções em comum, ou passe a mesma lista de endereços às duas.

O melhor modelo para esta máquina é o que casa mais funções por hora, não o que casa mais no total.

Medições até agora, todas com `qwen3-coder:30b` na CPU e `--tentativas 4 --rodadas 1 --minutos 12`:

| Prompt | Data | IGUAL | Tempo | Casadas por hora |
|---|---|---|---|---|
| v1 | 14/12/2026 | 4 de 15 | 29 min | 8,2 |
| v2 | 14/12/2026 | 6 de 15 | 31 min | 11,5 |

- **v1** não tinha esqueleto de struct e tinha a ABI dos floats errada. Além das 4, deixou 5 a 1–2
  instruções. Os erros viraram regras do prompt e dicas da ferramenta: esqueleto das structs, valor
  das constantes float, parâmetro não usado, argumento repassado, chamada virtual, resposta repetida.
- **v2** (`--rotulo v2`) é o prompt em uso.
  - Casou 088386B0 e 0887CE58, que o v1 não casou, e levou 08845D28 de 12 diferenças para 1.
  - Piorou um pouco em 0880B5FC (de 2 para 4 diferenças) e 08947278 (de 2 para 3).
  - Na 0880B5FC o modelo escreve no comentário que é uma chamada virtual, mas não declara a classe
    com `virtual`, mesmo com a regra no prompt. É limite do modelo, não falta de informação.
  - O banco da v2 tinha 17 funções, porque as 2 primeiras do laço já estavam no build local. A
    comparação com o v1 usa as 15 em comum.
- A amostra é pequena e a temperatura não é zero: a diferença de 2 funções é indício, não prova.

## 3. Rodar

```
mkdir -p experiments/llm
~/rm3-venv/bin/python tools/llm_decomp.py fila --max 64 --n 300 --sem-blocos <reservados> > experiments/llm/fila.txt
nohup ~/rm3-venv/bin/python tools/llm_decomp.py rodar --fila experiments/llm/fila.txt --aplicar \
    --modelo <modelo> > experiments/llm/rodada.log 2>&1 &
```

- **Antes da fila, os pacotes.** A decompilação do jogo é dividida em pacotes por bloco do
  `EBOOT_MAP.md` (`T-1NN` = bloco NN, `WORK_PACKAGES.md`), e o *assignee* da issue é a trava. O laço
  não entra num bloco que outra pessoa reservou:

  ```
  gh issue list --label package --state open --limit 300 --json title,assignees --jq '.[] |
    select((.title|test("^T-1[0-9][0-9]:")) and (.assignees|length > 0)) |
    "\(.title|capture("^T-1(?<b>[0-9][0-9])").b|tonumber) \(.assignees[0].login)"'
  ```

  Cada linha dá o bloco e quem o reservou. Passe em `--sem-blocos` os blocos de outras pessoas
  (`--sem-blocos 29,31`). Um bloco do próprio mantenedor pode entrar na fila.
- **`fila`** lista as funções do jogo que ainda são asm, das menores para as maiores. Ficam de fora:
  - as que usam VFPU ou `ext`/`ins`, que o GCC 3.3.3 não emite (T-02);
  - os 1.081 thunks de herança múltipla, que o compilador gera sozinho (P-110 em
    `docs/FINDINGS.md`; `--com-thunks` os inclui).

  Em 14/12/2026 sobravam 7.991 funções de até 120 bytes, das quais 1.269 de 8 bytes vêm primeiro.
  `--folha` deixa só as que não chamam outras.
- **`rodar`** sem `--aplicar` só mostra o prompt da primeira função. Com `--aplicar`, para cada função:
  1. monta o prompt: as regras (`tools/llm_prompt.md`), cinco funções que já casam como exemplo (o asm
     e o fonte), o asm da função, os tipos e as declarações que os cabeçalhos de `decomp/include/` já
     têm para os nomes que ela usa (T-60), e o rascunho do `m2c`. O modelo recebe e devolve um arquivo
     autocontido, sem `#include`: os tipos e as declarações vêm escritos nele;
  2. compila a resposta com `tools/psp_cc.sh` e as flags do jogo (P-102, P-108);
  3. compara com o EBOOT módulo relocação e devolve ao modelo a tabela lado a lado (alvo à esquerda,
     a resposta à direita);
  4. repete até casar, até `--tentativas` por rodada, `--rodadas` conversas novas partindo do melhor
     candidato, ou `--minutos` por função.

  Uma função que casa passa ainda por uma segunda compilação, que confere as constantes `float` com as
  do original (`tools/elf_cst_abs.py`).
- **Retoma.** Rodar de novo pula toda função que esse modelo já tentou (`--refazer` tenta de novo).
  Pode parar com Ctrl+C a qualquer hora.
- **Saída** em `experiments/llm/`:
  - `out/<endereço>/` guarda `prompt.txt`, cada tentativa (`tNN.cpp`, e `tNN.txt` com a resposta e a
    diferença), `melhor.cpp` e `resultado.json`;
  - `resultados.csv` tem uma linha por função: status, diferenças, tentativas, segundos e tokens.

## 4. Auditoria mecânica

```
~/rm3-venv/bin/python tools/llm_audit.py --todos
```

Não confia no laço: compila e compara de novo, do zero. Depois confere o que a comparação ignora:
- **Nomes.** Cada `func_X`, `D_X` ou nome de `symbols/` que o candidato usa tem de apontar para o
  endereço que o original tem naquele lugar. A comparação ignora o destino de `jal` e os imediatos de
  `%hi`/`%lo`, então um candidato que chama a função errada casaria sem isto. Testado: com
  `func_08837DA8` no lugar de `func_08837DA4`, o binário sai idêntico e a auditoria reprova.
- **Construções proibidas:** `asm`, `register`, `#pragma`, `volatile`, `__attribute__`, `goto`.
- **O que falta para o build:**
  - cada tipo novo num cabeçalho `include/unknown/UnkXXXXXXXX.h`;
  - um tipo que já existe em `include/` tem as duas visões juntadas;
  - as declarações novas;
  - o comentário da primeira linha.
- **Avisos para o revisor:**
  - uma assinatura diferente da que `include/unknown/functions.h` já tem;
  - um nome sem endereço conhecido;
  - um tipo cujo nome não segue `UnkXXXXXXXX`;
  - dados próprios (`.rodata`/`.data`/`.bss`, que o `configure.py` confere no original);
  - a função é apontada por dados do original. Numa vtable, ela é um membro virtual, e o revisor decide
    se ela fica como `func_X` com `extern "C"`;
  - construções com cara de casamento forçado.

Níveis: `ERRO` reprova, `PENDENTE` é trabalho da revisão e `AVISO` é para o revisor olhar.

## 5. Quase casou

Uma função com poucas diferenças (até umas 3) no `resultados.csv` é a mais barata para o Claude
terminar, porque a diferença já diz onde mexer. Outra saída é rodar de novo com outro modelo
(`--modelo`, `--refazer`). Uma função que nenhum modelo chega perto fica em asm para depois: isso não
é falha.

## 6. A revisão do Claude, função por função

**O lote que não pede nada além do próprio arquivo.** `tools/llm_integrate.py` faz os passos 3 a 6
sozinho para os candidatos que a auditoria aprova sem nenhum achado. São funções vazias, `return` de
constante, aritmética só com os argumentos: sem tipo novo, sem declaração, sem aviso.
- **O que ele faz.**
  - Põe funções vizinhas no mesmo arquivo.
  - Muda só a forma, nunca o código: tira `(void)` e o `return;` final.
  - Escreve as linhas do `decompiled.csv`.
  - Sem `--aplicar` só mostra.
- **Depois dele.** A revisão continua: ler o diff função por função (passos 2 e 5), depois os
  passos 7 e 8.
- **Pacotes.** `--sem-blocos` pula os blocos que têm pacote de outra pessoa ou aberto a contribuidores,
  como a `fila`.

**Getters e setters esperam** (decisão do mantenedor, 14/12/2026).
- **O tamanho.** Das funções de 8 B, uns dois terços leem ou gravam um campo de um ponteiro, e cada uma
  pediria um cabeçalho `UnkXXXXXXXX.h` de um campo só.
- **Por que esperar.** Nada prova que duas delas são o mesmo tipo (CONVENTIONS.md, "Two views of one
  type"), e seriam centenas de visões minúsculas para juntar depois.
- **Quando entram.** Junto com a classe, quando um construtor, uma vtable ou o código que passa o
  ponteiro mostrar o tipo inteiro.

Os candidatos casados ficam em `experiments/llm/`. Rodar o laço de novo não refaz a função.

Os outros candidatos passam pela lista abaixo, à mão.

1. **`llm_audit.py` sem `ERRO`.**
2. **Ler o C como código de gente.**
   - Um casamento forçado não entra, mesmo idêntico: variável inútil, cast sem motivo, expressão
     escrita torta só para mexer em registrador.
   - É melhor deixar a função em asm do que pôr no build um C que engana quem vier depois.
3. **Tipos** (CONVENTIONS.md, "Types"; nunca definidos no `.cpp`).
   - Cada tipo novo vai para o seu cabeçalho `include/unknown/UnkXXXXXXXX.h`:
     - com uma linha `RM3_OFFSET` por campo;
     - incluído, em ordem, no `include/unknown.h`.
   - O nome segue a regra das visões desconhecidas. Com vtable, é o endereço dos slots. Sem vtable, é a
     primeira função que mostra o tipo, que costuma ser a do próprio candidato.
   - Se o tipo já existe, juntar as duas visões ("Two views of one type").
   - Campos com nome neutro (`m_10C`), a menos que o uso deixe o sentido claro.
4. **Declarações.**
   - As funções e os globais que o candidato declarou no próprio arquivo vão para
     `include/unknown/functions.h`, em ordem de endereço.
   - A assinatura tem de bater com a que já está lá.
   - O `.cpp` passa a ter só `#include "unknown.h"`.
5. **Comentário da primeira linha:** o que a função faz, em inglês, sem chute.
   - A função continua `func_XXXXXXXX`: o modelo não dá nome (CONVENTIONS.md: nome chutado custa mais
     que nome nenhum).
6. **Arquivo e registro.**
   - O fonte vai para `decomp/src/unknown/<endereço>.cpp`.
   - Uma linha por função em `progress/decompiled.csv`.
7. **Prova final.**
   - `python3 decomp/configure.py && ninja -C decomp` termina em `OK`;
   - `tools/check_types.py` passa;
   - o objdiff mostra a função casada.
8. **Fechamento.**
   - `tools/progress.py --registrar` e as checagens do CI.
   - PR em lotes de umas 20 a 50 funções, com o modelo que gerou cada uma na descrição.
   - O PR cita o pacote de cada bloco que ele toca (`Part of #NN`), quando o bloco já tem pacote.

## Limites do laço

- **Uma função por arquivo.** O construtor com duas cópias (C2/C1), arquivos com várias funções e o
  inicializador estático continuam à mão. Uma função sozinha num arquivo é o "um arquivo por sequência
  de funções" das issues de bloco; os arquivos se juntam depois, quando a fronteira for conhecida.
- **Thunks e cópias COMDAT não são código do fonte.** Saem da classe quando ela é reconstruída. A fila
  pula os thunks; uma cópia COMDAT (método `inline`, virtual de uma classe sem função-chave) costuma
  aparecer como função apontada por uma vtable, e a auditoria avisa.
- **A comparação ignora os campos relocados.** Os nomes são conferidos na auditoria; os dados
  (`switch`, strings, globais do arquivo), no `configure.py`, quando o arquivo entra no build.
- **O modelo não dá nome a nada**, e o comentário que ele escreve é revisado como qualquer outro.
