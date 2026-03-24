"""Built-in LaTeX conference templates used to seed the paper_templates table."""

import json

BUILTIN_TEMPLATES: list[dict] = [
    {
        "name": "CVPR 2025",
        "conference": "CVPR",
        "description": "IEEE/CVF Conference on Computer Vision and Pattern Recognition 模版。双栏格式，10pt，Letter 纸张。",
        "files": [
            {
                "filename": "main.tex",
                "is_main": True,
                "content": r"""\documentclass[10pt,twocolumn,letterpaper]{article}

% ────────────────────────────────────────
% 核心包
% ────────────────────────────────────────
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{times}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{booktabs}
\usepackage{algorithm}
\usepackage{algorithmic}
\usepackage{xcolor}
\usepackage{caption}
\usepackage{subcaption}
\usepackage{multirow}
\usepackage{enumitem}
\usepackage[pagebackref=true,breaklinks=true,colorlinks,citecolor=blue,bookmarks=false]{hyperref}

% ── 如果有官方 cvpr.sty，取消下面注释 ──
% \usepackage[pagenumbers]{cvpr}

% ────────────────────────────────────────
% 元数据
% ────────────────────────────────────────
\def\cvprPaperID{****}
\def\confName{CVPR}
\def\confYear{2025}

\title{Your Paper Title Here: A Subtitle for More Detail}

\author{
  First Author\textsuperscript{1} \quad
  Second Author\textsuperscript{2} \quad
  Third Author\textsuperscript{1}\\[4pt]
  \textsuperscript{1}University One \quad
  \textsuperscript{2}University Two\\
  {\tt\small \{first, third\}@univ1.edu, second@univ2.edu}
}

\date{}

\begin{document}

\maketitle

% ────────────────────────────────────────
\begin{abstract}
  We present a novel approach for [task description].
  Our method leverages [key technique] to achieve [main result].
  Extensive experiments on [benchmarks] demonstrate that
  our approach outperforms existing state-of-the-art methods
  by [improvement] while maintaining [advantage].
  Code and models will be made publicly available.
\end{abstract}

% ────────────────────────────────────────
\section{Introduction}
\label{sec:intro}

Computer vision has witnessed remarkable progress in [area]~\cite{he2016deep, dosovitskiy2021an}.
Despite these advances, [challenge] remains an open problem.
In this paper, we address this challenge by proposing [method name].

Our key contributions are summarized as follows:
\begin{itemize}[nosep]
  \item We propose [contribution 1].
  \item We introduce [contribution 2].
  \item We achieve state-of-the-art results on [benchmarks].
\end{itemize}

% ────────────────────────────────────────
\section{Related Work}
\label{sec:related}

\paragraph{Topic A.}
Prior works~\cite{he2016deep} have explored \ldots

\paragraph{Topic B.}
Recent approaches~\cite{dosovitskiy2021an} focus on \ldots

% ────────────────────────────────────────
\section{Method}
\label{sec:method}

\subsection{Overview}

An overview of our framework is shown in Figure~\ref{fig:framework}.
Given an input $\mathbf{x} \in \mathbb{R}^{H \times W \times 3}$, our model
produces an output $\hat{\mathbf{y}}$.

\begin{figure}[t]
  \centering
  \fbox{\rule{0pt}{2in} \rule{0.9\linewidth}{0pt}}
  \caption{Overview of the proposed framework.
  (Replace this placeholder with your actual figure.)}
  \label{fig:framework}
\end{figure}

\subsection{Core Module}

The core module computes:
\begin{equation}
  \mathbf{z} = f_\theta(\mathbf{x}) = \sigma\!\left(
    \mathbf{W}_2 \, \text{ReLU}\!\left(\mathbf{W}_1 \mathbf{x} + \mathbf{b}_1\right)
    + \mathbf{b}_2
  \right)
  \label{eq:core}
\end{equation}
where $\sigma$ denotes the sigmoid function.

\subsection{Loss Function}

Our total loss is:
\begin{equation}
  \mathcal{L} = \mathcal{L}_{\text{cls}} + \lambda \mathcal{L}_{\text{reg}}
  + \mu \mathcal{L}_{\text{aux}}
  \label{eq:loss}
\end{equation}

% ────────────────────────────────────────
\section{Experiments}
\label{sec:exp}

\subsection{Experimental Setup}

\paragraph{Datasets.}
We evaluate on ImageNet-1K~\cite{he2016deep} and COCO~\cite{dosovitskiy2021an}.

\paragraph{Implementation Details.}
We use PyTorch with AdamW optimizer, learning rate $3 \times 10^{-4}$,
batch size 256, and train for 300 epochs on 8 NVIDIA A100 GPUs.

\subsection{Main Results}

\begin{table}[t]
  \centering
  \caption{Comparison with state-of-the-art on ImageNet-1K.}
  \label{tab:main}
  \begin{tabular}{l c c c}
    \toprule
    Method & Params (M) & FLOPs (G) & Top-1 (\%) \\
    \midrule
    ResNet-50~\cite{he2016deep}  & 25.6  & 4.1  & 76.1 \\
    ViT-B/16~\cite{dosovitskiy2021an} & 86.6  & 17.6 & 77.9 \\
    \midrule
    \textbf{Ours-S} & 22.1  & 3.8  & 78.3 \\
    \textbf{Ours-B} & 52.4  & 9.2  & \textbf{81.5} \\
    \bottomrule
  \end{tabular}
\end{table}

As shown in Table~\ref{tab:main}, our method achieves superior performance
while using fewer parameters.

\subsection{Ablation Study}

\begin{table}[t]
  \centering
  \caption{Ablation study on key components.}
  \label{tab:ablation}
  \begin{tabular}{ccc c}
    \toprule
    Module A & Module B & Module C & Top-1 (\%) \\
    \midrule
             &          &          & 76.1 \\
    \checkmark &        &          & 77.8 \\
    \checkmark & \checkmark &      & 79.6 \\
    \checkmark & \checkmark & \checkmark & \textbf{81.5} \\
    \bottomrule
  \end{tabular}
\end{table}

\subsection{Qualitative Results}

Figure~\ref{fig:qualitative} shows qualitative comparisons.

\begin{figure}[t]
  \centering
  \fbox{\rule{0pt}{1.5in} \rule{0.9\linewidth}{0pt}}
  \caption{Qualitative comparison with baselines. (Replace with actual figures.)}
  \label{fig:qualitative}
\end{figure}

% ────────────────────────────────────────
\section{Conclusion}
\label{sec:conclusion}

In this paper, we presented [method name] for [task].
Our approach introduces [key idea] and achieves state-of-the-art performance
on [benchmarks]. Future work includes [directions].

\paragraph{Acknowledgements.}
This work was supported by [funding].

% ────────────────────────────────────────

{\small
\bibliographystyle{ieeetr}
\bibliography{references}
}

\end{document}
""",
            },
            {
                "filename": "references.bib",
                "is_main": False,
                "content": r"""@inproceedings{he2016deep,
  title     = {Deep Residual Learning for Image Recognition},
  author    = {He, Kaiming and Zhang, Xiangyu and Ren, Shaoqing and Sun, Jian},
  booktitle = {Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR)},
  pages     = {770--778},
  year      = {2016}
}

@inproceedings{dosovitskiy2021an,
  title     = {An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale},
  author    = {Dosovitskiy, Alexey and Beyer, Lucas and Kolesnikov, Alexander and others},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2021}
}
""",
            },
        ],
    },
    {
        "name": "ICCV 2025",
        "conference": "ICCV",
        "description": "IEEE/CVF International Conference on Computer Vision 模版。与 CVPR 格式接近，双栏 10pt。",
        "files": [
            {
                "filename": "main.tex",
                "is_main": True,
                "content": r"""\documentclass[10pt,twocolumn,letterpaper]{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{times}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{booktabs}
\usepackage{xcolor}
\usepackage{caption}
\usepackage{subcaption}
\usepackage{enumitem}
\usepackage[pagebackref=true,breaklinks=true,colorlinks,citecolor=blue,bookmarks=false]{hyperref}

% ── 如果有官方 iccv.sty，取消下面注释 ──
% \usepackage[pagenumbers]{iccv}

\def\iccvPaperID{****}
\def\confName{ICCV}
\def\confYear{2025}

\title{Your ICCV Paper Title}

\author{
  First Author\textsuperscript{1} \quad
  Second Author\textsuperscript{2}\\[4pt]
  \textsuperscript{1}University One \quad
  \textsuperscript{2}University Two\\
  {\tt\small first@univ1.edu, second@univ2.edu}
}

\date{}

\begin{document}

\maketitle

\begin{abstract}
  We propose a novel method for [task].
  Our approach achieves [main result] on [benchmarks],
  outperforming prior state-of-the-art by [margin].
\end{abstract}

\section{Introduction}
Introduction and motivation~\cite{he2016deep}.
\begin{itemize}[nosep]
  \item Contribution 1.
  \item Contribution 2.
  \item Contribution 3.
\end{itemize}

\section{Related Work}
\paragraph{Area A.} Prior works~\cite{he2016deep} \ldots
\paragraph{Area B.} Recent methods~\cite{vaswani2017attention} \ldots

\section{Method}
\subsection{Problem Formulation}
Given input $\mathbf{x}$, we aim to learn a mapping $f: \mathcal{X} \to \mathcal{Y}$.

\subsection{Proposed Approach}
Our model consists of three components: encoder, fusion module, and decoder.

\begin{equation}
  \mathbf{h} = \text{Encoder}(\mathbf{x}), \quad
  \hat{\mathbf{y}} = \text{Decoder}(\text{Fusion}(\mathbf{h}))
\end{equation}

\section{Experiments}
\subsection{Setup}
Datasets, metrics, and baselines.

\subsection{Results}
\begin{table}[t]
  \centering
  \caption{Main results comparison.}
  \begin{tabular}{lcc}
    \toprule
    Method & Accuracy (\%) & FLOPs (G) \\
    \midrule
    Baseline A & 75.3 & 4.1 \\
    Baseline B & 77.9 & 8.5 \\
    \textbf{Ours} & \textbf{80.2} & \textbf{3.8} \\
    \bottomrule
  \end{tabular}
\end{table}

\subsection{Ablation Study}
Validate the contribution of each component.

\subsection{Qualitative Analysis}
Visualization and discussion.

\section{Conclusion}
Summary and future work.

{\small
\bibliographystyle{ieeetr}
\bibliography{references}
}

\end{document}
""",
            },
            {
                "filename": "references.bib",
                "is_main": False,
                "content": r"""@inproceedings{he2016deep,
  title     = {Deep Residual Learning for Image Recognition},
  author    = {He, Kaiming and Zhang, Xiangyu and Ren, Shaoqing and Sun, Jian},
  booktitle = {Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)},
  pages     = {770--778},
  year      = {2016}
}

@inproceedings{vaswani2017attention,
  title     = {Attention Is All You Need},
  author    = {Vaswani, Ashish and Shazeer, Noam and Parmar, Niki and others},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  year      = {2017}
}
""",
            },
        ],
    },
    {
        "name": "NeurIPS 2025",
        "conference": "NeurIPS",
        "description": "Conference on Neural Information Processing Systems 模版。单栏格式，适用于机器学习顶会。",
        "files": [
            {
                "filename": "main.tex",
                "is_main": True,
                "content": r"""\documentclass{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{algorithm}
\usepackage{algorithmic}
\usepackage{hyperref}
\usepackage{microtype}
\usepackage{xcolor}
\usepackage{enumitem}
\usepackage{natbib}

% ── 如果有官方 neurips_2025.sty，取消下面注释 ──
% \usepackage[preprint]{neurips_2025}

\title{Your NeurIPS Paper Title}

\author{
  First Author\thanks{Equal contribution.} \\
  Department of Computer Science\\
  University One\\
  \texttt{first@university.edu}
  \and
  Second Author\footnotemark[1] \\
  Department of Computer Science\\
  University Two\\
  \texttt{second@university.edu}
}

\begin{document}

\maketitle

\begin{abstract}
  We study the problem of [problem description].
  We propose [method name], a novel approach based on [key idea].
  Theoretically, we prove that [theoretical result].
  Empirically, our method achieves [result] on [benchmarks],
  improving over the best baseline by [margin].
\end{abstract}

\section{Introduction}
Machine learning has achieved \ldots \citep{he2016deep}.

Our contributions:
\begin{enumerate}[nosep]
  \item We propose [contribution 1].
  \item We provide theoretical analysis showing [result].
  \item Experiments on [benchmarks] demonstrate [improvement].
\end{enumerate}

\section{Related Work}
\paragraph{Topic A.} \citet{he2016deep} proposed \ldots
\paragraph{Topic B.} Recent work \citep{vaswani2017attention} \ldots

\section{Preliminaries}
\paragraph{Notation.}
Let $\mathcal{D} = \{(\mathbf{x}_i, y_i)\}_{i=1}^N$ denote the training set.

\paragraph{Background.}
We build upon [prior method] which minimizes:
\begin{equation}
  \min_\theta \frac{1}{N} \sum_{i=1}^N \ell(f_\theta(\mathbf{x}_i), y_i)
\end{equation}

\section{Method}
\subsection{Model Architecture}
We propose a model with $L$ layers \ldots

\subsection{Training Objective}
\begin{equation}
  \mathcal{L}(\theta) = \mathbb{E}_{(\mathbf{x},y) \sim \mathcal{D}}\!\left[
    \ell(f_\theta(\mathbf{x}), y)
  \right] + \lambda \|\theta\|_2^2
  \label{eq:objective}
\end{equation}

\subsection{Theoretical Analysis}
\begin{theorem}
Under Assumption 1, Algorithm 1 converges at rate $O(1/\sqrt{T})$.
\end{theorem}

\section{Experiments}
\subsection{Setup}
\paragraph{Datasets.} We use [datasets].
\paragraph{Baselines.} We compare against [methods].
\paragraph{Details.} AdamW, lr=$3\times10^{-4}$, batch size 512.

\subsection{Main Results}
\begin{table}[t]
  \centering
  \caption{Results on benchmark datasets.}
  \label{tab:results}
  \begin{tabular}{lcc}
    \toprule
    Method & Dataset A & Dataset B \\
    \midrule
    Baseline 1  & 82.1 & 76.4 \\
    Baseline 2  & 83.5 & 78.1 \\
    \textbf{Ours} & \textbf{85.7} & \textbf{79.2} \\
    \bottomrule
  \end{tabular}
\end{table}

\subsection{Ablation Study}
We ablate each component in Table~\ref{tab:results}.

\section{Conclusion}
We presented [method] for [task]. Future directions include \ldots

\bibliographystyle{plainnat}
\bibliography{references}

\appendix
\section{Proofs}
\label{app:proofs}
Detailed proofs go here.

\section{Additional Experiments}
\label{app:exp}
More results and visualizations.

\end{document}
""",
            },
            {
                "filename": "references.bib",
                "is_main": False,
                "content": r"""@inproceedings{he2016deep,
  title     = {Deep Residual Learning for Image Recognition},
  author    = {He, Kaiming and Zhang, Xiangyu and Ren, Shaoqing and Sun, Jian},
  booktitle = {Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR)},
  pages     = {770--778},
  year      = {2016}
}

@inproceedings{vaswani2017attention,
  title     = {Attention Is All You Need},
  author    = {Vaswani, Ashish and Shazeer, Noam and Parmar, Niki and others},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  year      = {2017}
}
""",
            },
        ],
    },
    {
        "name": "AAAI 2025",
        "conference": "AAAI",
        "description": "AAAI Conference on Artificial Intelligence 模版。适用于 AI 综合顶会。",
        "files": [
            {
                "filename": "main.tex",
                "is_main": True,
                "content": r"""\documentclass[letterpaper]{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{times}
\usepackage{helvet}
\usepackage{courier}
\usepackage[hyphens]{url}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{booktabs}
\usepackage{algorithm}
\usepackage{algorithmic}
\usepackage{xcolor}
\usepackage{enumitem}
\usepackage{hyperref}

% ── 如果有官方 aaai25.sty，取消下面注释 ──
% \usepackage{aaai25}

\title{Your AAAI Paper Title}
\author{
  First Author\textsuperscript{1},
  Second Author\textsuperscript{2} \\
  \textsuperscript{1}University One,
  \textsuperscript{2}University Two \\
  first@univ1.edu, second@univ2.edu
}

\begin{document}

\maketitle

\begin{abstract}
  We address the problem of [problem].
  We propose [method], which [key idea].
  Experiments on [benchmarks] show [results].
\end{abstract}

\section{Introduction}
State the problem, motivation, and contributions~\cite{silver2016mastering}.

\section{Related Work}
Review relevant literature.

\section{Problem Definition}
Let $\mathcal{G} = (\mathcal{V}, \mathcal{E})$ be a graph \ldots

\section{Proposed Approach}

\subsection{Framework Overview}
High-level description of the framework.

\subsection{Core Algorithm}
\begin{algorithm}[t]
  \caption{Our Proposed Algorithm}
  \label{alg:ours}
  \begin{algorithmic}[1]
    \REQUIRE Input data $\mathcal{D}$, learning rate $\eta$
    \ENSURE Trained model $f_\theta$
    \STATE Initialize parameters $\theta$
    \FOR{$t = 1$ to $T$}
      \STATE Sample mini-batch $\mathcal{B} \subset \mathcal{D}$
      \STATE Compute loss $\mathcal{L}(\theta; \mathcal{B})$
      \STATE $\theta \leftarrow \theta - \eta \nabla_\theta \mathcal{L}$
    \ENDFOR
    \RETURN $f_\theta$
  \end{algorithmic}
\end{algorithm}

\section{Experiments}

\subsection{Experimental Settings}
Datasets, metrics, and baselines.

\subsection{Results}
\begin{table}[t]
  \centering
  \caption{Main results.}
  \begin{tabular}{lcc}
    \toprule
    Method & Metric A & Metric B \\
    \midrule
    Baseline & 72.4 & 68.1 \\
    \textbf{Ours} & \textbf{76.8} & \textbf{73.5} \\
    \bottomrule
  \end{tabular}
\end{table}

\subsection{Analysis}
Detailed analysis of results.

\section{Conclusion}
Summary and future work.

\bibliographystyle{unsrt}
\bibliography{references}

\end{document}
""",
            },
            {
                "filename": "references.bib",
                "is_main": False,
                "content": r"""@article{silver2016mastering,
  title   = {Mastering the Game of {Go} with Deep Neural Networks and Tree Search},
  author  = {Silver, David and Huang, Aja and Maddison, Chris J and others},
  journal = {Nature},
  volume  = {529},
  pages   = {484--489},
  year    = {2016}
}
""",
            },
        ],
    },
    {
        "name": "ACL 2025",
        "conference": "ACL",
        "description": "Annual Meeting of the Association for Computational Linguistics 模版。适用于 NLP 顶会。",
        "files": [
            {
                "filename": "main.tex",
                "is_main": True,
                "content": r"""\documentclass[11pt]{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{times}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{booktabs}
\usepackage{hyperref}
\usepackage{microtype}
\usepackage{xcolor}
\usepackage{enumitem}
\usepackage{natbib}

% ── 如果有官方 acl.sty，取消下面注释 ──
% \usepackage[hyperref]{acl2025}

\title{Your ACL Paper Title}

\author{
  First Author \\
  Affiliation \\
  \texttt{first@example.com}
  \and
  Second Author \\
  Affiliation \\
  \texttt{second@example.com}
}

\begin{document}

\maketitle

\begin{abstract}
  We propose a novel approach for [NLP task].
  Our model achieves [results] on [benchmarks],
  establishing new state-of-the-art performance.
\end{abstract}

\section{Introduction}
Large language models \citep{devlin2019bert} have \ldots

\section{Related Work}
\paragraph{Pre-trained Models.} \citet{devlin2019bert} \ldots
\paragraph{Task-specific Methods.} Recent work \ldots

\section{Task Definition}
Given a sequence $\mathbf{x} = (x_1, \ldots, x_n)$, the goal is to predict $y$.

\section{Model}
\subsection{Architecture}
We build upon the Transformer encoder~\citep{devlin2019bert} \ldots

\subsection{Training Objective}
\begin{equation}
  \mathcal{L} = -\sum_{i} \log P(y_i \mid \mathbf{x}; \theta)
\end{equation}

\section{Experiments}

\subsection{Datasets}
We evaluate on GLUE benchmark.

\subsection{Results}
\begin{table}[t]
  \centering
  \caption{Results on GLUE test set.}
  \begin{tabular}{lccc}
    \toprule
    Model & MNLI & QQP & SST-2 \\
    \midrule
    BERT\textsubscript{base} & 84.6 & 71.2 & 93.5 \\
    \textbf{Ours}            & \textbf{87.2} & \textbf{74.8} & \textbf{95.1} \\
    \bottomrule
  \end{tabular}
\end{table}

\subsection{Analysis}
Error analysis and case studies.

\section{Conclusion}
Summary and future work.

\section*{Limitations}
We note the following limitations: \ldots

\section*{Ethics Statement}
Discussion of broader impacts.

\bibliographystyle{plainnat}
\bibliography{references}

\appendix
\section{Implementation Details}
Hyperparameters and computational budget.

\end{document}
""",
            },
            {
                "filename": "references.bib",
                "is_main": False,
                "content": r"""@inproceedings{devlin2019bert,
  title     = {{BERT}: Pre-training of Deep Bidirectional Transformers for Language Understanding},
  author    = {Devlin, Jacob and Chang, Ming-Wei and Lee, Kenton and Toutanova, Kristina},
  booktitle = {Proceedings of the Conference of the North American Chapter of the Association for Computational Linguistics (NAACL)},
  pages     = {4171--4186},
  year      = {2019}
}
""",
            },
        ],
    },
    {
        "name": "ECCV 2024",
        "conference": "ECCV",
        "description": "European Conference on Computer Vision 模版。Springer LNCS 风格，适用于欧洲计算机视觉顶会。",
        "files": [
            {
                "filename": "main.tex",
                "is_main": True,
                "content": r"""\documentclass[runningheads]{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{booktabs}
\usepackage{hyperref}
\usepackage{xcolor}
\usepackage{enumitem}

% ── ECCV 使用 Springer LNCS 格式 ──
% 如果有 llncs.cls，将 \documentclass 改为:
%   \documentclass[runningheads]{llncs}
% 并从 https://www.springer.com/gp/computer-science/lncs 下载

\title{Your ECCV Paper Title}

\author{First Author\textsuperscript{1} \and Second Author\textsuperscript{2}}

\date{}

\begin{document}

\maketitle

\begin{abstract}
  We present a novel approach for [task] in computer vision.
  Our method achieves [results] on [benchmarks].

  \noindent\textbf{Keywords:} Computer Vision, Deep Learning, Your Keywords
\end{abstract}

\section{Introduction}
Vision research has advanced significantly~\cite{he2016deep}.

\section{Related Work}
Prior approaches to [task] include \ldots

\section{Method}
\subsection{Overview}
We propose a framework consisting of \ldots

\subsection{Technical Details}
The key operation is defined as:
\begin{equation}
  \mathbf{o} = \text{Attn}(\mathbf{Q}, \mathbf{K}, \mathbf{V})
  = \text{softmax}\!\left(\frac{\mathbf{Q}\mathbf{K}^\top}{\sqrt{d}}\right)\mathbf{V}
\end{equation}

\section{Experiments}
\subsection{Setup}
We follow standard protocols on [benchmarks].

\subsection{Results}
\begin{table}[t]
  \centering
  \caption{Comparison on [benchmark].}
  \begin{tabular}{lcc}
    \toprule
    Method & mAP & FPS \\
    \midrule
    Baseline & 42.1 & 25.3 \\
    \textbf{Ours} & \textbf{45.8} & \textbf{31.2} \\
    \bottomrule
  \end{tabular}
\end{table}

\section{Conclusion}
Summary and outlook.

\bibliographystyle{unsrt}
\bibliography{references}

\end{document}
""",
            },
            {
                "filename": "references.bib",
                "is_main": False,
                "content": r"""@inproceedings{he2016deep,
  title     = {Deep Residual Learning for Image Recognition},
  author    = {He, Kaiming and Zhang, Xiangyu and Ren, Shaoqing and Sun, Jian},
  booktitle = {Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR)},
  pages     = {770--778},
  year      = {2016}
}
""",
            },
        ],
    },
]


def get_seed_templates() -> list[dict]:
    """Return template records ready for database insertion."""
    result = []
    for tpl in BUILTIN_TEMPLATES:
        result.append(
            {
                "name": tpl["name"],
                "conference": tpl["conference"],
                "description": tpl["description"],
                "is_builtin": True,
                "user_id": None,
                "files_json": json.dumps(tpl["files"], ensure_ascii=False),
            }
        )
    return result
