%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%  tcc.cls
%  ---------------------------------------------------------------------------
%  MODELO (TEMPLATE) para trabalhos acadêmicos no FORMATO DE ARTIGO CIENTÍFICO
%  do Centro Universitário FEI — usado nos Anais dos Trabalhos de Conclusão
%  de Curso (TCC), Programa INOVA FEI.
%
%  Este arquivo NÃO é o modelo de monografia/relatório tradicional: ele define
%  o layout de ARTIGO CIENTÍFICO (duas colunas, estilo de citação numerado
%  IEEE, capa compacta com resumo e palavras-chave) exigido para a submissão
%  aos Anais. Alunos que precisarem de um modelo em outro formato devem
%  verificar com a coordenação se este é o template correto para o seu caso.
%
%  OBJETIVO DESTE ARQUIVO
%  Concentrar TODA a formatação (pacotes, cores, fontes, cabeçalho/rodapé,
%  comandos de título/autores/resumo etc.) em um único lugar, para que o
%  arquivo main.tex entregue ao aluno contenha apenas o CONTEÚDO do artigo.
%  Isso evita que o aluno edite acidentalmente a formatação oficial.
%
%  COMO MANTER ESTA CLASSE (leia antes de editar):
%   - Cada bloco abaixo tem um comentário "SEÇÃO: ..." explicando o que faz.
%   - Sempre que alterar um valor numérico aqui (margens, recuo, etc.),
%     lembre de conferir o arquivo main.tex.
%   - Testado com: pdflatex + biber (NÃO usar bibtex clássico — ver SEÇÃO
%     BIBLIOGRAFIA abaixo).
%   - O nome fornecido em \ProvidesClass abaixo (tcc) precisa ser IGUAL ao
%     nome do arquivo (tcc.cls) e ao usado em \documentclass{tcc} no
%     main.tex. Se um dia renomear o arquivo, atualize os três lugares juntos.
%
%
% Autor: Rafael Gomes Alves
% Versão: 2º Semestre de 2026
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{tcc}[2026/08/18 v1.1 Modelo de artigo científico - Anais TCC INOVA FEI]

% A classe é apenas uma "casca" em cima de article: reaproveitamos toda a
% engenharia de article (secionamento, listas, etc.) e só sobrescrevemos o
% que precisa ser diferente. Opções fixas: papel A4, corpo 10pt, duas
% colunas — exigidas pelo padrão dos Anais, por isso não são deixadas como
% opção para o aluno escolher.
\LoadClass[a4paper,10pt,twocolumn]{article}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: CODIFICAÇÃO E IDIOMA
% - fontenc T1: garante que os acentos do português sejam tratados como
%   glifos reais (e não "compostos"), o que melhora a hifenização e a
%   extração/cópia de texto do PDF final.
% - inputenc utf8: redundante em instalações LaTeX modernas (2018+), mas
%   mantido explicitamente por compatibilidade com instalações mais antigas
%   de MiKTeX/TeX Live que alguns alunos ainda podem ter.
% - babel brazilian: ativa os padrões de hifenização do português do Brasil.
%   Sem isso, palavras longas em colunas estreitas podem gerar espaçamento
%   feio (overfull/underfull hbox) por falta de quebra de linha correta.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\RequirePackage[T1]{fontenc}
\RequirePackage[utf8]{inputenc}
\RequirePackage[brazilian]{babel}
% csquotes: biblatex recomenda este pacote sempre que babel/polyglossia está
% carregado, para que \enquote{...} produza aspas corretas conforme o idioma
% ativo (evita o aviso "csquotes missing" ao compilar com biber).
\RequirePackage{csquotes}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: GEOMETRIA DA PÁGINA (margens)
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\RequirePackage[a4paper,
  top=2cm,
  bottom=3cm,   
  left=2cm,
  right=2cm,
  footskip=0.8cm
]{geometry}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: PACOTES GERAIS
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\RequirePackage{graphicx}          % inserir figuras (logo, gráficos)
\RequirePackage{float}             % opção [H] para figuras/tabelas fixas
\RequirePackage{caption}           % personalizar legendas de figura/tabela
\RequirePackage{xcolor}            % cores (azulFEI, grayFEI)
\RequirePackage{fancyhdr}          % cabeçalho e rodapé personalizados
\RequirePackage{helvet}            % fonte Helvetica (usada em títulos/legendas)
\RequirePackage{titlesec}          % personalizar \section e \subsection
\RequirePackage{paracol}           % suporte usado pela capa em duas colunas
\RequirePackage{indentfirst}       % indenta também o primeiro parágrafo da seção
\RequirePackage{ragged2e}          % \justifying no resumo

% Fonte do corpo do texto: o texto do modelo instrui "Times New Roman
% tamanho 10", mas a classe article, sozinha, usa Computer Modern (a fonte
% padrão do LaTeX) — não Times. mathptmx troca as fontes de texto E de
% matemática por um clone Type 1 de Times, resolvendo essa divergência.
\RequirePackage{mathptmx}

\setlength{\parindent}{0.5cm}      % corrigido: antes 2em (~0,7cm) != 0,5cm do texto


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: BIBLIOGRAFIA (biblatex)
% - style=ieee: numeração [1], [2]... exigida pelo modelo.
% - backend=biber: OBRIGATÓRIO usar o motor "biber" para compilar a
%   bibliografia (não o "bibtex" clássico). No Overleaf isso é automático;
%   em instalação local (TeXstudio, MiKTeX, TeX Live) o aluno deve
%   configurar o "bibliography backend" como biber.
% - url=false, doi=true: Não exibe URL junto do DOI,
%   já que o DOI sozinho já permite localizar o trabalho.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\RequirePackage[
  style=ieee,
  sorting=nty,
  language=portuguese,
  backend=biber,
  url=false,
  doi=true,
  isbn=false
]{biblatex}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: CORES INSTITUCIONAIS
% Definidas ANTES de qualquer comando que as utilize (captionsetup,
% titleformat etc.), para evitar depender da execução adiada do LaTeX.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\definecolor{azulFEI}{HTML}{0070C0}
\definecolor{grayFEI}{HTML}{7F7F7F}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: LEGENDAS DE FIGURA E TABELA
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\captionsetup[figure]{
  labelfont={color=azulFEI, bf, small, sf},
  textfont={small, sf},
  font=footnotesize,
  labelsep=period,
  name=Figura,
  justification=raggedright,
  singlelinecheck=false
}

\captionsetup[table]{
  labelfont={color=azulFEI, bf, small, sf},
  textfont={small, sf},
  font=footnotesize,
  labelsep=period,
  name=Tabela,
  justification=raggedright,
  singlelinecheck=false
}

% Tabelas numeradas em algarismos romanos (Tabela I, II, III...)
\renewcommand{\thetable}{\Roman{table}}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: TÍTULOS DE SEÇÃO E SUBSEÇÃO
% \section  -> algarismos romanos (I, II, III...), azul, negrito, 11pt
% \subsection -> letras (A, B, C...), cinza, itálico, 10pt
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\newcommand{\helvet}[1]{{\fontfamily{phv}\selectfont #1}}

\titleformat{\subsection}
  {\color{grayFEI}\normalfont\fontfamily{phv}\selectfont\itshape\fontsize{10}{12}\selectfont}
  {\thesubsection.}{0.2em}{}
\renewcommand{\thesubsection}{\Alph{subsection}}

\titleformat{\section}
  {\color{azulFEI}\normalfont\fontfamily{phv}\selectfont\bfseries\fontsize{11}{13}\selectfont}
  {\thesection.}{0.2em}{}
\renewcommand{\thesection}{\Roman{section}}
% Espaço vertical antes/depois do título de seção (esq., antes, depois).
% Nota: a versão anterior do modelo tinha esta linha duplicada com valores
% conflitantes (uma delas nunca tinha efeito); mantida apenas a que valia.
\titlespacing*{\section}{0pt}{10pt}{0pt}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: COMANDOS DA "CAPA" DO ARTIGO (título, autores, resumo...)
% O aluno só precisa CHAMAR esses comandos com o conteúdo dele; a aparência
% (fonte, tamanho, cor, espaçamento) já vem definida aqui.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\newcommand{\inovatitle}[1]{%
  \noindent{\fontsize{18}{20}{\helvet{\textbf{\textcolor{azulFEI}{#1}}}}}\vspace{25pt}
}

\newcommand{\autores}[1]{
  \helvet{\fontsize{11}{20}\selectfont\textbf{\textit{#1}}}
}
\newcommand{\orientador}[1]{
  \helvet{\fontsize{11}{20}\selectfont\textbf{\textit{#1}}}
}
\newcommand{\filiacao}[1]{
  \helvet{\fontsize{10}{20}\selectfont{\textit{#1}}}
}
\newcommand{\email}[1]{
  \helvet{\fontsize{10}{20}\selectfont{\textit{#1}}\newline}
}
\newcommand{\resumo}[1]{%
  \vspace{15pt}
  \noindent
  {\helvet{\fontsize{12}{20}\selectfont\textbf{\textcolor{azulFEI}{Resumo:}}}}
  \justifying #1
  \newline
}
\newcommand{\keyword}[1]{
  \noindent\helvet{\fontsize{12}{20}\selectfont\textbf{\textcolor{azulFEI}{Palavras-chaves:}}} #1 \vspace{25pt}
}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: COMANDO "\inovacapa"
% Empacota o truque de LaTeX necessário para fazer um bloco de largura
% total (título/autores/resumo) aparecer ANTES do texto em duas colunas
% (\twocolumn[ ... ] + @twocolumnfalse). O aluno não precisa entender nem
% ver esse mecanismo: no main.tex ele só escreve
%   \inovacapa{
%     \inovatitle{...} \autores{...} ... \keyword{...}
%   }
%
% IMPORTANTE PARA MANUTENÇÃO: isto é um \newcommand de UM argumento, e não
% um \newenvironment (\begin{...}/\end{...}). \newenvironment insere um
% \begingroup/\endgroup automático em torno do conteúdo, e esse agrupamento
% extra quebra a forma como \twocolumn[...] processa seu argumento opcional
% (gera erros "Missing }" / "Too many }'s" difíceis de rastrear). Se um dia
% quiser mudar a sintaxe para \begin{inovacapa}...\end{inovacapa}, teste com
% cuidado — foi exatamente essa troca que causou o problema durante o
% desenvolvimento desta classe.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\newcommand{\inovacapa}[1]{%
  \twocolumn[\begin{@twocolumnfalse}\raggedright #1\end{@twocolumnfalse}]%
}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: CABEÇALHO E RODAPÉ
% \inovasemestre controla o texto do canto superior direito (ex.:
% "1º semestre/2025"). O aluno (ou o coordenador, ao gerar o modelo de
% cada semestre) troca só isso no main.tex com:
%   \renewcommand{\inovasemestre}{2º semestre/2026}
% sem precisar tocar em fancyhdr.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Valor padrão — é sempre sobrescrito pelo \renewcommand no main.tex de cada
% semestre, então não é preciso atualizá-lo aqui a cada edição do modelo.
\newcommand{\inovasemestre}{2º semestre/2026}

\setlength{\headsep}{1cm}
\pagestyle{fancy}
\fancyhead{}
\renewcommand{\headrulewidth}{0.3pt}
\setlength{\headheight}{1.2cm}
\lhead{Trabalho de Conclusão de Curso}
\rhead{\helvet{\inovasemestre}}

\fancyfoot{}
\lfoot{
  \fontfamily{phv}\fontsize{8}{10}\selectfont
  Centro Universitário FEI, São Bernardo do Campo -- SP\\
  \vspace{-4pt}\rule{\textwidth}{1pt}
}
\rfoot{\fontfamily{phv}\fontsize{8}{10}\selectfont \thepage}


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% SEÇÃO: ESPAÇAMENTO ENTRE COLUNAS
% Deve bater com o valor "Coluna" da Tabela I do main.tex (1,0 cm).
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\setlength{\columnsep}{1cm}        % corrigido: antes 20pt (~0,70cm) != 1,0cm da Tabela I

\endinput