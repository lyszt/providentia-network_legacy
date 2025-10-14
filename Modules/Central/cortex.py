import os
import asyncio
from typing import Any, Dict, Optional
from rich.console import Console
from google import genai

# Math reasoning deps
import sympy as sp
import numpy as np
import matplotlib
matplotlib.use('Agg')  # headless rendering
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

from Modules.Language.response import Language


class Cortex:
    """Central orchestrator for console, language, and math reasoning.

    - Provides a shared Console instance
    - Manages Gemini client lifecycle
    - Exposes language helpers (simple_response, from_prompt)
    - Provides math reasoning (symbolic, matrices, plotting)
    """
    def __init__(self):
        self.console = Console()
        self._gemini_token = os.getenv("GEMINI_TOKEN")
        self._gemini_client = genai.Client(api_key=self._gemini_token) if self._gemini_token else None
        self._language: Optional[Language] = None

    # Availability
    def available(self) -> bool:
        return self._gemini_client is not None

    # Language
    def _ensure_language(self) -> Optional[Language]:
        if not self._gemini_client:
            return None
        if self._language is None:
            self._language = Language(self._gemini_client, self.console)
        return self._language

    def simple_response(self, lang: str, context: str) -> str:
        lang_obj = self._ensure_language()
        if not lang_obj:
            return 'Language model offline.'
        return asyncio.run(lang_obj.generate_simple_response([lang, context]))

    def from_prompt(self, prompt: str) -> str:
        lang_obj = self._ensure_language()
        if not lang_obj:
            return 'Language model offline.'
        return asyncio.run(lang_obj.generate_from_prompt(prompt))

    def weather_explanation(self, weather_data: Any) -> str:
        prompt = f"Based on the city of Chapecó, explain this weather: {weather_data}. Describe it plainly in paragraphs."
        return self.from_prompt(prompt)

    # Math helpers
    @staticmethod
    def _sympy_symbols(vars: str = 'x'):
        symbols = tuple(sp.symbols(vars))
        # Ensure single symbol returns symbol not tuple
        return symbols[0] if len(symbols) == 1 else symbols

    def math_op(self, op: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Perform a math operation. Returns structured dict {ok, result|error, image_path?}."""
        try:
            if op in {"simplify", "expand", "factor", "diff", "integrate", "limit"}:
                expr = payload.get('expression')
                var = payload.get('variable', 'x')
                point = payload.get('point', 0)
                if not expr:
                    return {"ok": False, "error": "expression_required"}
                x = self._sympy_symbols(var)
                f = sp.sympify(expr)
                if op == 'simplify':
                    res = sp.simplify(f)
                elif op == 'expand':
                    res = sp.expand(f)
                elif op == 'factor':
                    res = sp.factor(f)
                elif op == 'diff':
                    res = sp.diff(f, x)
                elif op == 'integrate':
                    res = sp.integrate(f, x)
                elif op == 'limit':
                    res = sp.limit(f, x, sp.sympify(point))
                return {"ok": True, "result": str(res)}

            if op == 'solve':
                equation = payload.get('equation')
                var = payload.get('variable', 'x')
                if not equation:
                    return {"ok": False, "error": "equation_required"}
                x = self._sympy_symbols(var)
                eq = sp.sympify(equation)
                res = sp.solve(eq, x)
                return {"ok": True, "result": [str(r) for r in res]}

            if op in {"det", "inv", "eigenvals"}:
                matrix_str = payload.get('matrix')
                if not matrix_str:
                    return {"ok": False, "error": "matrix_required"}
                # Expect matrix like "[[1,2],[3,4]]"
                M = sp.Matrix(eval(matrix_str, {"__builtins__": {}}, {}))
                if op == 'det':
                    res = M.det()
                    return {"ok": True, "result": str(res)}
                elif op == 'inv':
                    res = M.inv()
                    return {"ok": True, "result": str(res)}
                elif op == 'eigenvals':
                    vals = M.eigenvals()
                    out = {str(k): int(v) for k, v in vals.items()}
                    return {"ok": True, "result": out}

            if op == 'plot_2d':
                expr = payload.get('function') or payload.get('expression')
                var = payload.get('variable', 'x')
                if not expr:
                    return {"ok": False, "error": "function_required"}
                x = self._sympy_symbols(var)
                f = sp.sympify(expr)
                f_np = sp.lambdify(x, f, modules=['numpy'])
                xs = np.linspace(-10, 10, 800)
                ys = f_np(xs)
                plt.figure(figsize=(6,4))
                plt.plot(xs, ys)
                plt.grid(True)
                plt.title(f"y = {expr}")
                out_path = os.path.join(os.getcwd(), 'graph_2d.jpg')
                plt.savefig(out_path, bbox_inches='tight')
                plt.close()
                return {"ok": True, "image_path": out_path}

            if op == 'plot_3d':
                expr = payload.get('function') or payload.get('expression')
                if not expr:
                    return {"ok": False, "error": "function_required"}
                x, y = self._sympy_symbols('x y')
                f = sp.sympify(expr)
                f_np = sp.lambdify((x, y), f, modules=['numpy'])
                xs = np.linspace(-5, 5, 100)
                ys = np.linspace(-5, 5, 100)
                X, Y = np.meshgrid(xs, ys)
                Z = f_np(X, Y)
                fig = plt.figure(figsize=(6,4))
                ax = fig.add_subplot(111, projection='3d')
                ax.plot_surface(X, Y, Z, cmap='viridis', linewidth=0, antialiased=True)
                ax.set_title(f"z = {expr}")
                out_path = os.path.join(os.getcwd(), 'graph_3d.jpg')
                fig.savefig(out_path, bbox_inches='tight')
                plt.close(fig)
                return {"ok": True, "image_path": out_path}

            return {"ok": False, "error": "unknown_math_op", "op": op}
        except Exception as e:
            self.console.log(f"[Cortex.math_op] error: {e}")
            return {"ok": False, "error": str(e)}


cortex = Cortex()
console = cortex.console

