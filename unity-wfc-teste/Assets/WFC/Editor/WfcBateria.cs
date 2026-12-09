// Bateria ampliada do teste de WFC (rodar em batchmode: -executeMethod WfcBateria.Run).
// Compara ordens de colapso (menor entropia = WFC clássico, varredura, aleatória, ordem fixa sem propagação)
// e, desde 09/12 (b): menor entropia com cache (mesmos mundos, mais rápida), menor entropia com heap e
// ordem fixa com domínios pré-propagados (as casas impostas são propagadas uma vez antes do sorteio).
// em várias paisagens, tamanhos e sementes. Grava o CSV em <projeto>/Resultados_bateria/.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using PcgWfc;

public static class WfcBateria
{
    public enum Ordem { MenorEntropia, MenorEntropiaRapida, MenorEntropiaHeap, Varredura, Aleatoria, FixaSemPropagacao, FixaPrePropagada }

    // paisagem: as 5 originais (pesos e domínios do WfcCore) + 3 novas, só para a bateria
    public class Paisagem
    {
        public string Nome; public Preset? Original;
        public float Bias, Contrast;
        public Func<float, float, float> Shape;   // (dx, dz) em fração do lado, centro = 0
        public Func<int, float> Mult;
        public Func<float, float, int> Domain;     // (dx, dz)
    }

    static float G(float dx, float dz, float cx, float cz, float r) { float a = (dx - cx) / r, b = (dz - cz) / r; return (float)Math.Exp(-(a * a + b * b)); }
    static float Borda(float dx, float dz) { return Math.Max(Math.Abs(dx), Math.Abs(dz)); }

    public static List<Paisagem> Paisagens()
    {
        var l = new List<Paisagem>();
        foreach (Preset p in Enum.GetValues(typeof(Preset))) l.Add(new Paisagem { Nome = p.ToString(), Original = p });
        l.Add(new Paisagem
        {
            Nome = "Arquipelago", Bias = .36f, Contrast = 1.5f,
            Shape = (dx, dz) => .45f * Math.Max(G(dx, dz, -.2f, -.18f, .13f), Math.Max(G(dx, dz, .22f, -.1f, .11f), Math.Max(G(dx, dz, -.05f, .22f, .12f), G(dx, dz, .2f, .24f, .08f)))) - .2f,
            Mult = t => 1f,
            Domain = (dx, dz) => Borda(dx, dz) > .47f ? Tiles.Bit(0) : Tiles.FULL
        });
        l.Add(new Paisagem
        {
            Nome = "Cordilheira", Bias = .4f, Contrast = 1.3f,
            Shape = (dx, dz) => .7f * (float)Math.Exp(-Math.Pow((dz - .15f * (float)Math.Sin(dx * 9)) / .12, 2)) - .1f,
            Mult = t => t == 12 ? 2f : 1f,
            Domain = (dx, dz) => Borda(dx, dz) > .47f ? Tiles.Bit(2, 3) : Tiles.FULL
        });
        l.Add(new Paisagem
        {
            Nome = "Litoral", Bias = .3f, Contrast = 1.2f,
            Shape = (dx, dz) => -.35f + 1.1f * (dx + .5f) * .6f,
            Mult = t => t == 1 ? 2.5f : 1f,
            Domain = (dx, dz) => dx < -.47f ? Tiles.Bit(0) : Tiles.FULL
        });
        return l;
    }

    static float[] Pesos(Paisagem p, int S, int seed)
    {
        if (p.Original.HasValue) return Wfc.CellWeights(p.Original.Value, S, seed);
        const int N = Tiles.N; var f = Wfc.Noise(S, seed); var wc = new float[S * S * N]; float c = (S - 1) / 2f;
        for (int z = 0; z < S; z++)
            for (int x = 0; x < S; x++)
            {
                int i = z * S + x;
                float fv = Math.Min(1f, Math.Max(0f, p.Bias + p.Contrast * (f[i] - .5f) + p.Shape((x - c) / S, (z - c) / S)));
                for (int t = 0; t < N; t++)
                {
                    float dd = Tiles.All[t].Elev - fv;
                    wc[i * N + t] = Tiles.All[t].W * p.Mult(t) * (float)Math.Exp(-dd * dd / (2 * .1f * .1f)) + 1e-4f;
                }
            }
        return wc;
    }
    static int[] Dominios(Paisagem p, int S)
    {
        if (p.Original.HasValue) return Wfc.Domains(p.Original.Value, S);
        var d = new int[S * S]; float c = (S - 1) / 2f;
        for (int z = 0; z < S; z++)
            for (int x = 0; x < S; x++)
            {   // a casa mais externa conta como borda (±0,5), igual ao WfcCore.Domains
                float dx = x == 0 ? -.5f : x == S - 1 ? .5f : (x - c) / S, dz = z == 0 ? -.5f : z == S - 1 ? .5f : (z - c) / S;
                d[z * S + x] = p.Domain(dx, dz);
            }
        return d;
    }

    // mesmo laço do WFC clássico do WfcCore; só muda a escolha da próxima casa
    static WorldResult Resolver(Ordem o, int S, float[] w, int[] dom0, Rng rnd)
    {
        const int N = Tiles.N; var res = new WorldResult { Size = S }; var livres = new List<int>();
        for (int restart = 0; restart < 400; restart++, res.Restarts++)
        {
            var dom = (int[])dom0.Clone(); var st = new Stack<int>();
            for (int i = 0; i < S * S; i++) st.Push(i);
            if (!Wfc.Propagate(dom, S, st)) continue;
            bool ok = true; int cursor = 0;
            if (o == Ordem.MenorEntropiaRapida) { if (cacheM == null || cacheM.Length != S * S) { cacheM = new int[S * S]; cacheH = new double[S * S]; } for (int i = 0; i < S * S; i++) cacheM[i] = -1; }
            if (o == Ordem.Aleatoria)
            {
                livres.Clear(); for (int i = 0; i < S * S; i++) livres.Add(i);
                for (int i = S * S - 1; i > 0; i--) { int j = Math.Min(i, (int)(rnd.Next() * (i + 1))); int tmp = livres[i]; livres[i] = livres[j]; livres[j] = tmp; }
            }
            for (; ; )
            {
                int best = -1;
                if (o == Ordem.MenorEntropia)
                {
                    double bh = 1e9;
                    for (int i = 0; i < S * S; i++)
                    {
                        int m = dom[i]; if ((m & (m - 1)) == 0) continue;
                        double sw = 0, sl = 0;
                        for (int t = 0; t < N; t++) if ((m >> t & 1) != 0) { double q = w[i * N + t]; sw += q; sl += q * Math.Log(q); }
                        double h = Math.Log(sw) - sl / sw + 1e-6 * rnd.Next();
                        if (h < bh) { bh = h; best = i; }
                    }
                }
                else if (o == Ordem.MenorEntropiaRapida)
                {   // igual ao laço acima (mesmo sorteio do desempate), mas só recalcula a entropia de casas cujo domínio mudou
                    double bh = 1e9;
                    for (int i = 0; i < S * S; i++)
                    {
                        int m = dom[i]; if ((m & (m - 1)) == 0) continue;
                        if (cacheM[i] != m) { cacheM[i] = m; cacheH[i] = Entropia(m, w, i * N); }
                        double h = cacheH[i] + 1e-6 * rnd.Next();
                        if (h < bh) { bh = h; best = i; }
                    }
                }
                else if (o == Ordem.Varredura)
                {
                    while (cursor < S * S && (dom[cursor] & (dom[cursor] - 1)) == 0) cursor++;
                    if (cursor < S * S) best = cursor;
                }
                else
                {   // aleatória: segue uma permutação sorteada no início da tentativa (= sortear entre as casas ainda abertas)
                    while (cursor < S * S && (dom[livres[cursor]] & (dom[livres[cursor]] - 1)) == 0) cursor++;
                    if (cursor < S * S) best = livres[cursor];
                }
                if (best < 0) break;
                dom[best] = 1 << Wfc.Pick(dom[best], w, best * N, rnd);
                st.Clear(); st.Push(best);
                if (!Wfc.Propagate(dom, S, st)) { ok = false; break; }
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

    static int[] cacheM; static double[] cacheH;
    static double Entropia(int m, float[] w, int off)
    {
        double sw = 0, sl = 0;
        for (int t = 0; t < Tiles.N; t++) if ((m >> t & 1) != 0) { double q = w[off + t]; sw += q; sl += q * Math.Log(q); }
        return Math.Log(sw) - sl / sw;
    }

    // propagação igual à do WfcCore, anotando as casas cujo domínio mudou
    static bool PropagarAnotando(int[] dom, int S, Stack<int> st, List<int> mudou)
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
                if (nw != dom[nb]) { dom[nb] = nw; st.Push(nb); mudou.Add(nb); }
            }
        }
        return true;
    }

    // heap mínimo de (chave, casa, domínio da época); entradas velhas são descartadas ao sair
    class Heap
    {
        double[] k = new double[64]; int[] c = new int[64], m = new int[64]; public int Count;
        public void Clear() { Count = 0; }
        public void Push(double key, int cell, int mask)
        {
            if (Count == k.Length) { Array.Resize(ref k, Count * 2); Array.Resize(ref c, Count * 2); Array.Resize(ref m, Count * 2); }
            int i = Count++;
            while (i > 0) { int p = (i - 1) / 2; if (k[p] <= key) break; k[i] = k[p]; c[i] = c[p]; m[i] = m[p]; i = p; }
            k[i] = key; c[i] = cell; m[i] = mask;
        }
        public void Pop(out int cell, out int mask)
        {
            cell = c[0]; mask = m[0]; Count--;
            if (Count == 0) return;
            double key = k[Count]; int cc = c[Count], mm = m[Count]; int i = 0;
            for (; ; )
            {
                int a = 2 * i + 1; if (a >= Count) break;
                if (a + 1 < Count && k[a + 1] < k[a]) a++;
                if (k[a] >= key) break;
                k[i] = k[a]; c[i] = c[a]; m[i] = m[a]; i = a;
            }
            k[i] = key; c[i] = cc; m[i] = mm;
        }
    }

    // menor entropia com heap: mesma regra (entropia de Shannon dos pesos + desempate aleatório), mas o
    // desempate é sorteado uma vez por casa no início de cada tentativa; por isso os mundos não são os mesmos do laço original
    static WorldResult ResolverHeap(int S, float[] w, int[] dom0, Rng rnd)
    {
        const int N = Tiles.N; var res = new WorldResult { Size = S }; var heap = new Heap(); var mudou = new List<int>(); var ruido = new double[S * S];
        for (int restart = 0; restart < 400; restart++, res.Restarts++)
        {
            var dom = (int[])dom0.Clone(); var st = new Stack<int>();
            for (int i = 0; i < S * S; i++) st.Push(i);
            if (!Wfc.Propagate(dom, S, st)) continue;
            heap.Clear();
            for (int i = 0; i < S * S; i++)
            {
                ruido[i] = 1e-6 * rnd.Next(); int m = dom[i];
                if ((m & (m - 1)) != 0) heap.Push(Entropia(m, w, i * N) + ruido[i], i, m);
            }
            bool ok = true;
            for (; ; )
            {
                int best = -1;
                while (heap.Count > 0)
                {
                    int c, m; heap.Pop(out c, out m);
                    if (dom[c] == m && (m & (m - 1)) != 0) { best = c; break; }
                }
                if (best < 0) break;
                dom[best] = 1 << Wfc.Pick(dom[best], w, best * N, rnd);
                st.Clear(); st.Push(best); mudou.Clear();
                if (!PropagarAnotando(dom, S, st, mudou)) { ok = false; break; }
                foreach (int c in mudou) { int m = dom[c]; if ((m & (m - 1)) != 0) heap.Push(Entropia(m, w, c * N) + ruido[c], c, m); }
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

    // ordem fixa com domínios pré-propagados: as casas impostas são propagadas uma vez (pré-processamento clássico)
    // e o sorteio linha a linha usa esses domínios podados; durante o sorteio não há propagação nem reinício
    static WorldResult FixaPre(int S, float[] w, int[] dom0, Rng rnd)
    {
        var dom = (int[])dom0.Clone(); var st = new Stack<int>();
        for (int i = 0; i < S * S; i++) st.Push(i);
        if (!Wfc.Propagate(dom, S, st)) dom = dom0;
        return Fixa(S, w, dom, rnd);
    }

    static WorldResult Fixa(int S, float[] w, int[] dom0, Rng rnd)
    {
        var g = new int[S * S];
        for (int z = 0; z < S; z++)
            for (int x = 0; x < S; x++)
            {
                int i = z * S + x, a = dom0[i];
                if (x > 0) a &= Tiles.Allow[g[i - 1]];
                if (z > 0) a &= Tiles.Allow[g[i - S]];
                if (a == 0) a = dom0[i];
                g[i] = Wfc.Pick(a, w, i * Tiles.N, rnd);
            }
        return new WorldResult { Size = S, Cells = g };
    }

    public static WorldResult Gerar(Paisagem p, Ordem o, int S, int seed)
    {
        var rnd = new Rng(seed * 7919 + 13);
        var w = Pesos(p, S, seed); var d = Dominios(p, S);
        var r = o == Ordem.FixaSemPropagacao ? Fixa(S, w, d, rnd)
              : o == Ordem.FixaPrePropagada ? FixaPre(S, w, d, rnd)
              : o == Ordem.MenorEntropiaHeap ? ResolverHeap(S, w, d, rnd)
              : Resolver(o, S, w, d, rnd);
        if (r.Cells != null) r.Conflicts = Wfc.FindConflicts(r.Cells, S);
        return r;
    }

    static string Raiz() { return Path.GetFullPath(Path.Combine(UnityEngine.Application.dataPath, "..")); }

    public static void Run()
    {
        System.Threading.Thread.CurrentThread.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
        string dir = Path.Combine(Raiz(), "Resultados_bateria"); Directory.CreateDirectory(dir);
        string csv = Path.Combine(dir, "bateria_ordens_tamanhos_2026-12-09b.csv");
        var log = new StringBuilder();

        // 1) conferência: a reimplementação dá os mesmos mundos que o WfcCore
        bool igual = true;
        foreach (Preset pr in Enum.GetValues(typeof(Preset)))
            foreach (int s in new[] { 12, 26 })
                for (int seed = 1; seed <= 5; seed++)
                {
                    var p = Paisagens().First(x => x.Original == pr);
                    var a = Wfc.Generate(pr, Method.Classic, s, seed); var b = Gerar(p, Ordem.MenorEntropia, s, seed);
                    var c = Wfc.Generate(pr, Method.FixedOrder, s, seed); var d = Gerar(p, Ordem.FixaSemPropagacao, s, seed);
                    var e = Gerar(p, Ordem.MenorEntropiaRapida, s, seed);
                    if (!a.Cells.SequenceEqual(b.Cells) || !c.Cells.SequenceEqual(d.Cells) || !a.Cells.SequenceEqual(e.Cells)) igual = false;
                }
        UnityEngine.Debug.Log("[Bateria] reimplementacao identica ao WfcCore (incl. menor entropia rapida): " + (igual ? "sim" : "NAO"));

        int[] tamanhos = { 12, 26, 40, 64, 96 };
        Func<int, int> sementes = s => s <= 40 ? 200 : s == 64 ? 40 : 12;
        const double orcamentoMs = 150000; // por configuração
        File.WriteAllText(csv, "paisagem,ordem,tamanho,mundos,validos_pct,achou_pct,media_casas_conflito,media_reinicios,ms_medio,ms_p95,interrompido\n");
        var geral = Stopwatch.StartNew();
        foreach (var p in Paisagens())
            foreach (Ordem o in Enum.GetValues(typeof(Ordem)))
                foreach (int s in tamanhos)
                {
                    int ok = 0, achou = 0, n = 0; long conf = 0, rest = 0; var tempos = new List<double>(); var sw = Stopwatch.StartNew(); bool parou = false;
                    for (int seed = 1; seed <= sementes(s); seed++)
                    {
                        var t0 = Stopwatch.StartNew(); var r = Gerar(p, o, s, seed); tempos.Add(t0.Elapsed.TotalMilliseconds);
                        n++; if (r.Valid) ok++; if (r.Found) achou++; conf += r.Conflicts.Count; rest += r.Restarts;
                        if (sw.Elapsed.TotalMilliseconds > orcamentoMs && seed < sementes(s)) { parou = true; break; }
                    }
                    tempos.Sort();
                    string linha = string.Format("{0},{1},{2},{3},{4:0.0},{5:0.0},{6:0.0},{7:0.00},{8:0.00},{9:0.00},{10}",
                        p.Nome, o, s, n, 100.0 * ok / n, 100.0 * achou / n, conf / (double)n, rest / (double)n, tempos.Average(), tempos[(int)Math.Min(tempos.Count - 1, Math.Ceiling(.95 * tempos.Count) - 1)], parou ? "sim" : "nao");
                    File.AppendAllText(csv, linha + "\n");
                    UnityEngine.Debug.Log("[Bateria] " + linha + "  (total " + geral.Elapsed.TotalSeconds.ToString("0") + " s)");
                }
        UnityEngine.Debug.Log("[Bateria] fim. CSV: " + csv);
    }
}
#endif
