// Núcleo do WFC (sem dependência do Unity), igual ao da página 3D do projeto:
// peças são colunas de terreno; o WFC clássico (menor entropia + propagação) e o gerador de ordem fixa
// (o que o circuito quântico QWFC ideal sorteia) usam as mesmas regras.
using System;
using System.Collections.Generic;

namespace PcgWfc
{
    public enum Kind { Water, Sand, Grass, Tree, Flower, Stone, Snow }
    public enum Method { Classic, FixedOrder }
    public enum Preset { Vale, Ilha, Floresta, Montanha, Campo }

    public struct TileDef
    {
        public string Name; public int H; public Kind Kind; public float W; public float Elev;
        public TileDef(string n, int h, Kind k, float w, float e) { Name = n; H = h; Kind = k; W = w; Elev = e; }
    }

    public static class Tiles
    {
        // nome, altura (em blocos), tipo, peso base, "altitude" preferida (0 = lago, 1 = pico nevado)
        public static readonly TileDef[] All =
        {
            new TileDef("Água", 2, Kind.Water, 1.2f, 0f),          // 0
            new TileDef("Areia", 2, Kind.Sand, 1.0f, .12f),        // 1
            new TileDef("Grama", 2, Kind.Grass, 2.0f, .3f),        // 2
            new TileDef("Grama alta", 3, Kind.Grass, 1.5f, .4f),   // 3
            new TileDef("Colina", 4, Kind.Grass, .8f, .55f),       // 4
            new TileDef("Árvore", 2, Kind.Tree, .18f, .3f),        // 5
            new TileDef("Árvore na colina", 3, Kind.Tree, .12f, .45f), // 6
            new TileDef("Flores", 2, Kind.Flower, .5f, .3f),       // 7
            new TileDef("Pedra", 4, Kind.Stone, .5f, .6f),         // 8
            new TileDef("Pedra alta", 5, Kind.Stone, .5f, .72f),   // 9
            new TileDef("Pico", 6, Kind.Stone, .08f, .8f),         // 10
            new TileDef("Neve", 6, Kind.Snow, .3f, .9f),           // 11
            new TileDef("Neve alta", 7, Kind.Snow, .3f, 1f),       // 12
        };
        public const int N = 13;
        public static readonly int FULL = (1 << N) - 1;
        public static readonly int[] Allow = new int[N];   // Allow[a] = máscara das peças que podem ficar ao lado de a
        public static readonly int[] Sup = new int[1 << N]; // Sup[máscara] = união dos Allow das peças da máscara

        static Tiles()
        {
            int[][] l =
            {
                new[]{0,1}, new[]{0,1,2,3,7}, new[]{1,2,3,5,6,7}, new[]{1,2,3,4,5,6,7}, new[]{3,4,6,8,9},
                new[]{2,3,5,6,7}, new[]{2,3,4,5,6}, new[]{1,2,3,5,7}, new[]{3,4,6,8,9}, new[]{4,8,9,10,11},
                new[]{9,10,11,12}, new[]{9,10,11,12}, new[]{10,11,12}
            };
            for (int a = 0; a < N; a++) foreach (int b in l[a]) { Allow[a] |= 1 << b; Allow[b] |= 1 << a; }
            for (int m = 0; m < Sup.Length; m++)
            {
                int s = 0;
                for (int t = 0; t < N; t++) if ((m >> t & 1) != 0) s |= Allow[t];
                Sup[m] = s;
            }
        }
        public static int Bit(params int[] t) { int m = 0; foreach (int x in t) m |= 1 << x; return m; }
    }

    public class WorldResult
    {
        public int Size;
        public int[] Cells;          // índice da peça por casa (z * Size + x); null se não achou solução
        public List<int> Conflicts = new List<int>();
        public int Restarts;
        public bool Found { get { return Cells != null; } }
        public bool Valid { get { return Cells != null && Conflicts.Count == 0; } }
    }

    // gerador pseudoaleatório pequeno e determinístico (mulberry32)
    public class Rng
    {
        uint a;
        public Rng(int seed) { a = unchecked((uint)seed); }
        public double Next()
        {
            unchecked
            {
                a += 0x6D2B79F5u; uint t = a;
                t = (t ^ (t >> 15)) * (t | 1u);
                t ^= t + (t ^ (t >> 7)) * (t | 61u);
                return (t ^ (t >> 14)) / 4294967296.0;
            }
        }
    }

    public static class PresetInfo
    {
        public static string Name(Preset p)
        {
            switch (p)
            {
                case Preset.Vale: return "Vale com lago";
                case Preset.Ilha: return "Ilha";
                case Preset.Floresta: return "Floresta";
                case Preset.Montanha: return "Montanha";
                default: return "Campo florido";
            }
        }
        // d = distância ao centro (fração do lado), e = distância à borda tipo xadrez (0 a 0,5)
        public static float Bias(Preset p) { switch (p) { case Preset.Vale: return .4f; case Preset.Ilha: return .38f; case Preset.Floresta: return .34f; case Preset.Montanha: return .42f; default: return .3f; } }
        public static float Contrast(Preset p) { switch (p) { case Preset.Vale: return 1.7f; case Preset.Ilha: return 1.5f; case Preset.Floresta: return 1.3f; case Preset.Montanha: return 1.4f; default: return 1.0f; } }
        public static float Shape(Preset p, float d)
        {
            switch (p)
            {
                case Preset.Vale: return -.5f * (float)Math.Exp(-Math.Pow(d / .16, 2));
                case Preset.Ilha: return .45f * (float)Math.Exp(-Math.Pow(d / .28, 2)) - .15f;
                case Preset.Montanha: return .75f * (float)Math.Exp(-Math.Pow(d / .26, 2));
                default: return 0f;
            }
        }
        public static float Mult(Preset p, int t)
        {
            switch (p)
            {
                case Preset.Floresta: return t == 5 ? 7f : t == 6 ? 6f : t == 7 ? 2f : 1f;
                case Preset.Montanha: return t == 12 ? 2.5f : t == 11 ? .5f : 1f;
                case Preset.Campo: return t == 7 ? 7f : t == 5 ? .5f : t == 6 ? .4f : 1f;
                default: return 1f;
            }
        }
        public static int Domain(Preset p, float d, float e)
        {
            switch (p)
            {
                case Preset.Ilha: return e > .47f ? Tiles.Bit(0) : Tiles.FULL;
                case Preset.Montanha: return e > .47f ? Tiles.Bit(2, 3) : (d < .07f ? Tiles.Bit(12) : Tiles.FULL);
                default: return Tiles.FULL;
            }
        }
    }

    public static class Wfc
    {
        const int N = Tiles.N;

        public static float[] Noise(int S, int seed)
        {
            var r = new Rng(seed * 131 + 5);
            int[] G = { 3, 6, 12 }; float[] A = { .6f, .3f, .1f };
            var grids = new float[3][];
            for (int k = 0; k < 3; k++) { int n = G[k] + 2; grids[k] = new float[n * n]; for (int i = 0; i < grids[k].Length; i++) grids[k][i] = (float)r.Next(); }
            var o = new float[S * S];
            for (int z = 0; z < S; z++)
                for (int x = 0; x < S; x++)
                {
                    float v = 0;
                    for (int k = 0; k < 3; k++)
                    {
                        int n = G[k] + 2; float fx = x / (float)(S - 1) * G[k], fz = z / (float)(S - 1) * G[k];
                        int x0 = (int)Math.Floor(fx), z0 = (int)Math.Floor(fz);
                        float tx = Sm(fx - x0), tz = Sm(fz - z0); var a = grids[k];
                        float p00 = a[z0 * n + x0], p10 = a[z0 * n + x0 + 1], p01 = a[(z0 + 1) * n + x0], p11 = a[(z0 + 1) * n + x0 + 1];
                        v += A[k] * ((p00 * (1 - tx) + p10 * tx) * (1 - tz) + (p01 * (1 - tx) + p11 * tx) * tz);
                    }
                    o[z * S + x] = v;
                }
            return o;
        }
        static float Sm(float t) { return t * t * (3 - 2 * t); }

        // pesos por casa: peso base da peça x altitude esperada naquele ponto (ruído suave + forma da paisagem)
        public static float[] CellWeights(Preset p, int S, int seed)
        {
            var f = Noise(S, seed); var wc = new float[S * S * N]; float c = (S - 1) / 2f;
            for (int z = 0; z < S; z++)
                for (int x = 0; x < S; x++)
                {
                    int i = z * S + x; float d = (float)Math.Sqrt(((x - c) / S) * ((x - c) / S) + ((z - c) / S) * ((z - c) / S));
                    float fv = Math.Min(1f, Math.Max(0f, PresetInfo.Bias(p) + PresetInfo.Contrast(p) * (f[i] - .5f) + PresetInfo.Shape(p, d)));
                    for (int t = 0; t < N; t++)
                    {
                        float dd = Tiles.All[t].Elev - fv;
                        wc[i * N + t] = Tiles.All[t].W * PresetInfo.Mult(p, t) * (float)Math.Exp(-dd * dd / (2 * .1f * .1f)) + 1e-4f;
                    }
                }
            return wc;
        }
        public static int[] Domains(Preset p, int S)
        {
            var d = new int[S * S]; float c = (S - 1) / 2f;
            for (int z = 0; z < S; z++)
                for (int x = 0; x < S; x++)
                {
                    float dx = (x - c) / S, dz = (z - c) / S;
                    // a casa mais externa conta como borda (±0,5) em qualquer tamanho; em 12x12 ela ficava a 0,458 e a regra "> 0,47" não agia
                    if (x == 0) dx = -.5f; else if (x == S - 1) dx = .5f;
                    if (z == 0) dz = -.5f; else if (z == S - 1) dz = .5f;
                    d[z * S + x] = PresetInfo.Domain(p, (float)Math.Sqrt(dx * dx + dz * dz), Math.Max(Math.Abs(dx), Math.Abs(dz)));
                }
            return d;
        }
        public static int Pick(int mask, float[] w, int off, Rng rnd)
        {
            float s = 0; for (int t = 0; t < N; t++) if ((mask >> t & 1) != 0) s += w[off + t];
            float r = (float)rnd.Next() * s; int last = 0;
            for (int t = 0; t < N; t++) if ((mask >> t & 1) != 0) { last = t; r -= w[off + t]; if (r <= 0) return t; }
            return last;
        }
        public static bool Propagate(int[] dom, int S, Stack<int> st)
        {
            while (st.Count > 0)
            {
                int c = st.Pop(); int m = Tiles.Sup[dom[c]]; int x = c % S, z = c / S;
                for (int k = 0; k < 4; k++)
                {
                    int nx = x + (k == 0 ? 1 : 0) - (k == 1 ? 1 : 0), nz = z + (k == 2 ? 1 : 0) - (k == 3 ? 1 : 0);
                    if (nx < 0 || nz < 0 || nx >= S || nz >= S) continue;
                    int nb = nz * S + nx, nw = dom[nb] & m;
                    if (nw == 0) return false;
                    if (nw != dom[nb]) { dom[nb] = nw; st.Push(nb); }
                }
            }
            return true;
        }

        // WFC clássico: casa de menor entropia, colapso pelos pesos, propagação, reinício em contradição
        static WorldResult Classic(int S, float[] w, int[] dom0, Rng rnd)
        {
            var res = new WorldResult { Size = S };
            for (int restart = 0; restart < 400; restart++, res.Restarts++)
            {
                var dom = (int[])dom0.Clone(); var st = new Stack<int>();
                for (int i = 0; i < S * S; i++) st.Push(i);
                if (!Propagate(dom, S, st)) continue;
                bool ok = true;
                for (; ; )
                {
                    int best = -1; double bh = 1e9;
                    for (int i = 0; i < S * S; i++)
                    {
                        int m = dom[i]; if ((m & (m - 1)) == 0) continue;
                        double sw = 0, sl = 0;
                        for (int t = 0; t < N; t++) if ((m >> t & 1) != 0) { double q = w[i * N + t]; sw += q; sl += q * Math.Log(q); }
                        double h = Math.Log(sw) - sl / sw + 1e-6 * rnd.Next();
                        if (h < bh) { bh = h; best = i; }
                    }
                    if (best < 0) break;
                    dom[best] = 1 << Pick(dom[best], w, best * N, rnd);
                    st.Clear(); st.Push(best);
                    if (!Propagate(dom, S, st)) { ok = false; break; }
                }
                if (ok)
                {
                    res.Cells = new int[S * S];
                    for (int i = 0; i < S * S; i++) { int t = 0; while ((dom[i] >> t & 1) == 0) t++; res.Cells[i] = t; }
                    return res;
                }
            }
            return res;
        }

        // Ordem fixa: casa por casa (linha a linha), olhando só a esquerda e a de cima.
        // É a distribuição exata que o circuito QWFC ideal sorteia. Pode quebrar regras.
        static WorldResult Fixed(int S, float[] w, int[] dom0, Rng rnd)
        {
            var g = new int[S * S];
            for (int z = 0; z < S; z++)
                for (int x = 0; x < S; x++)
                {
                    int i = z * S + x, a = dom0[i];
                    if (x > 0) a &= Tiles.Allow[g[i - 1]];
                    if (z > 0) a &= Tiles.Allow[g[i - S]];
                    if (a == 0) a = dom0[i];
                    g[i] = Pick(a, w, i * N, rnd);
                }
            return new WorldResult { Size = S, Cells = g };
        }

        public static List<int> FindConflicts(int[] g, int S)
        {
            var flag = new bool[S * S];
            for (int z = 0; z < S; z++)
                for (int x = 0; x < S; x++)
                {
                    int i = z * S + x;
                    if (x + 1 < S && (Tiles.Allow[g[i]] >> g[i + 1] & 1) == 0) { flag[i] = true; flag[i + 1] = true; }
                    if (z + 1 < S && (Tiles.Allow[g[i]] >> g[i + S] & 1) == 0) { flag[i] = true; flag[i + S] = true; }
                }
            var l = new List<int>(); for (int i = 0; i < S * S; i++) if (flag[i]) l.Add(i); return l;
        }

        public static WorldResult Generate(Preset preset, Method method, int size, int seed)
        {
            var rnd = new Rng(seed * 7919 + 13);
            var w = CellWeights(preset, size, seed); var d = Domains(preset, size);
            var r = method == Method.Classic ? Classic(size, w, d, rnd) : Fixed(size, w, d, rnd);
            if (r.Cells != null) r.Conflicts = FindConflicts(r.Cells, size);
            return r;
        }
    }
}
