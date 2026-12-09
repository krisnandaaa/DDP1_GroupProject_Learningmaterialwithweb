(function () {
  const MIPS_REGISTER_RE = /^\$(?:s[0-7]|t[0-9]|a[0-3]|v[01]|k[01]|gp|sp|fp|ra|zero|at)(?:\b|$)/;

  function looksLikeInlineMath(expr) {
    const inner = expr.trim();
    if (!inner || inner.length > 240 || inner.includes('\n')) return false;
    // Reject MIPS assembly registers like $t0, $sp, $ra
    if (MIPS_REGISTER_RE.test('$' + inner)) return false;
    // If it contains explicit LaTeX commands, caret, subscript, or math operators, treat as math
    if (/[\\^_{}=<>±×÷∑∫√≤≥≠≈∞+\-*/|]/.test(inner)) {
      const wordCount = (inner.match(/\b[a-z]{4,}\b/g) || []).length;
      if (wordCount > 5 && !/[\\^_{}]/.test(inner)) return false;
      return true;
    }
    // Single short variable, number, or simple function call like $x$, $48$, $0.70$, $f(x)$
    if (/^-?\d+(?:[.,]\d+)?$/.test(inner)) return true;
    if (/^[A-Za-z](?:\([A-Za-z0-9,\s]+\))?$/.test(inner)) return true;
    return false;
  }

  function convertSafeInlineDollars(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    const textNodes = [];
    let node;
    while ((node = walker.nextNode())) {
      const parentTag = node.parentElement ? node.parentElement.tagName : '';
      if (parentTag === 'CODE' || parentTag === 'PRE' || parentTag === 'TEXTAREA' || parentTag === 'SCRIPT') {
        continue;
      }
      if (node.nodeValue && node.nodeValue.includes('$')) {
        textNodes.push(node);
      }
    }

    textNodes.forEach((textNode) => {
      const src = textNode.nodeValue;
      // Match single $...$ (not $$...$$)
      const replaced = src.replace(/(?<!\$)\$(?!\$)([^\n$]{1,240}?)(?<!\$)\$(?!\$)/g, (full, inner) => {
        if (looksLikeInlineMath(inner)) {
          return '\\(' + inner.trim() + '\\)';
        }
        return full;
      });
      if (replaced !== src) {
        textNode.nodeValue = replaced;
      }
    });
  }

  function renderLatexBlocks(container) {
    const blocks = container.querySelectorAll('[data-latex-block]');
    blocks.forEach((el) => {
      if (el.dataset.katexDone === '1') return;
      const raw = (el.textContent || '').trim();
      if (!raw) return;
      let expr = raw;
      if (expr.startsWith('$$') && expr.endsWith('$$')) {
        expr = expr.slice(2, -2).trim();
      } else if (expr.startsWith('\\[') && expr.endsWith('\\]')) {
        expr = expr.slice(2, -2).trim();
      } else if (expr.startsWith('\\(') && expr.endsWith('\\)')) {
        expr = expr.slice(2, -2).trim();
      } else if (expr.startsWith('$') && expr.endsWith('$') && expr.length > 2) {
        expr = expr.slice(1, -1).trim();
      }
      if (window.katex) {
        try {
          window.katex.render(expr, el, { displayMode: true, throwOnError: false, strict: false });
          el.dataset.katexDone = '1';
        } catch (err) {
          // Leave plain text fallback cleanly if rendering fails
        }
      }
    });
  }

  window.renderAcademicMath = function (targetRoot) {
    const scope = targetRoot || document;
    renderLatexBlocks(scope);

    if (!window.renderMathInElement) return;
    const regions = scope.classList && scope.classList.contains('math-render')
      ? [scope]
      : scope.querySelectorAll('.math-render');

    regions.forEach((el) => {
      convertSafeInlineDollars(el);
      window.renderMathInElement(el, {
        delimiters: [
          { left: '$$', right: '$$', display: true },
          { left: '\\[', right: '\\]', display: true },
          { left: '\\(', right: '\\)', display: false },
        ],
        throwOnError: false,
        strict: false,
        ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code'],
      });
    });
  };

  document.addEventListener('DOMContentLoaded', () => {
    window.renderAcademicMath(document);
  });

  document.body.addEventListener('htmx:afterSwap', () => {
    window.renderAcademicMath(document);
  });
})();
