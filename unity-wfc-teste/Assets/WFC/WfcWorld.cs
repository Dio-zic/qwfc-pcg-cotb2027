// Gera e mostra um mundo low poly a partir do WFC (WfcCore.cs).
// Sem prefabs, texturas ou materiais para configurar: o terreno, as árvores e as pedras são malhas
// criadas por código. Ao apertar Play numa cena vazia, o mundo aparece sozinho (veja WfcBootstrap).
using System.Collections.Generic;
using UnityEngine;
using PcgWfc;

public class WfcWorld : MonoBehaviour
{
    [Header("Geração")]
    public Preset paisagem = Preset.Vale;
    public Method metodo = Method.Classic;
    [Range(12, 40)] public int tamanho = 26;
    public int semente = 1;

    [Header("Aparência")]
    public float alturaPorBloco = 0.6f;   // altura de 1 "bloco" de altura da peça, em metros
    public bool girarSozinho = true;

    // ---- estado ----
    WorldResult atual;
    readonly List<GameObject> partes = new List<GameObject>();
    readonly Dictionary<int, Material> materiais = new Dictionary<int, Material>();
    string status = "";
    bool painelAberto;
    string textoSemente = "1";
    string resultadoMedida = "";
    Camera cam;
    float th = .8f, ph = .95f, dist = 36f;
    Vector2 rolagem;
    static readonly string[] nomesPaisagem = { "Vale", "Ilha", "Floresta", "Montanha", "Campo" };
    static readonly string[] nomesMetodo = { "WFC clássico", "QWFC ideal (ordem fixa)" };

    void Start()
    {
        cam = Camera.main;
        textoSemente = semente.ToString();
        Gerar();
        dist = tamanho * 1.35f + 4f;
    }

    // ---------------------------------------------------------------- geração
    [ContextMenu("Gerar agora")]
    public void Gerar()
    {
        Limpar();
        var t0 = System.Diagnostics.Stopwatch.StartNew();
        atual = Wfc.Generate(paisagem, metodo, tamanho, semente);
        double ms = t0.Elapsed.TotalMilliseconds;
        if (!atual.Found) { status = "Não achei solução. Tente outra semente."; return; }
        Construir(atual);
        status = atual.Conflicts.Count > 0
            ? atual.Conflicts.Count + " casas quebram regras (marcadas em vermelho) · " + ms.ToString("0") + " ms"
            : "Mundo válido · " + ms.ToString("0") + " ms" + (atual.Restarts > 0 ? " · " + atual.Restarts + " reinícios" : "");
    }

    void Limpar()
    {
        foreach (var g in partes) if (g != null) { if (Application.isPlaying) Destroy(g); else DestroyImmediate(g); }
        partes.Clear();
    }

    // ---------------------------------------------------------------- malha por cor
    class CorMalha { public List<Vector3> v = new List<Vector3>(); public List<int> t = new List<int>(); public Color cor; }
    class Construtor
    {
        public Dictionary<int, CorMalha> malhas = new Dictionary<int, CorMalha>();
        CorMalha Pega(Color c)
        {
            Color32 k = c; int chave = k.r | (k.g << 8) | (k.b << 16) | (k.a << 24);
            CorMalha m; if (!malhas.TryGetValue(chave, out m)) { m = new CorMalha { cor = c }; malhas[chave] = m; }
            return m;
        }
        // triângulo com vértices próprios (sombreamento chapado, estilo low poly); "dentro" define o lado de fora
        public void Tri(Color c, Vector3 a, Vector3 b, Vector3 cc, Vector3 dentro)
        {
            Vector3 n = Vector3.Cross(b - a, cc - a);
            if (Vector3.Dot(n, (a + b + cc) / 3f - dentro) < 0) { Vector3 tmp = b; b = cc; cc = tmp; }
            var m = Pega(c); int i = m.v.Count; m.v.Add(a); m.v.Add(b); m.v.Add(cc); m.t.Add(i); m.t.Add(i + 1); m.t.Add(i + 2);
        }
        public void Cima(Color c, Vector3 a, Vector3 b, Vector3 cc) { Tri(c, a, b, cc, (a + b + cc) / 3f - Vector3.up); }
        public void Cone(Color c, Vector3 baseCentro, float raio, float altura, int lados, float giro)
        {
            Vector3 topo = baseCentro + Vector3.up * altura, meio = baseCentro + Vector3.up * altura * .35f;
            for (int i = 0; i < lados; i++)
            {
                float a0 = giro + i * Mathf.PI * 2f / lados, a1 = giro + (i + 1) * Mathf.PI * 2f / lados;
                Vector3 p0 = baseCentro + new Vector3(Mathf.Cos(a0), 0, Mathf.Sin(a0)) * raio, p1 = baseCentro + new Vector3(Mathf.Cos(a1), 0, Mathf.Sin(a1)) * raio;
                Tri(c, p0, p1, topo, meio);
                Tri(c, p0, p1, baseCentro, meio);
            }
        }
        public void Cilindro(Color c, Vector3 baseCentro, float raio, float altura, int lados)
        {
            Vector3 meio = baseCentro + Vector3.up * altura / 2f;
            for (int i = 0; i < lados; i++)
            {
                float a0 = i * Mathf.PI * 2f / lados, a1 = (i + 1) * Mathf.PI * 2f / lados;
                Vector3 d0 = new Vector3(Mathf.Cos(a0), 0, Mathf.Sin(a0)) * raio, d1 = new Vector3(Mathf.Cos(a1), 0, Mathf.Sin(a1)) * raio;
                Vector3 b0 = baseCentro + d0, b1 = baseCentro + d1, t0 = b0 + Vector3.up * altura, t1 = b1 + Vector3.up * altura;
                Tri(c, b0, b1, t1, meio); Tri(c, b0, t1, t0, meio);
                Tri(c, t0, t1, baseCentro + Vector3.up * altura, meio);
            }
        }
        // bola low poly: octaedro subdividido, achatada em y e com leve irregularidade
        public void Bola(Color c, Vector3 centro, float raio, float achata, int semente)
        {
            Vector3[] V = { Vector3.up, Vector3.down, Vector3.right, Vector3.left, Vector3.forward, Vector3.back };
            int[][] F = { new[]{0,2,4}, new[]{0,4,3}, new[]{0,3,5}, new[]{0,5,2}, new[]{1,4,2}, new[]{1,3,4}, new[]{1,5,3}, new[]{1,2,5} };
            foreach (var f in F)
            {
                Vector3 a = V[f[0]], b = V[f[1]], d = V[f[2]];
                Vector3 ab = (a + b).normalized, bd = (b + d).normalized, da = (d + a).normalized;
                Vector3[][] T = { new[]{a, ab, da}, new[]{ab, b, bd}, new[]{da, bd, d}, new[]{ab, bd, da} };
                foreach (var t in T)
                {
                    Vector3 p0 = Forma(centro, t[0], raio, achata, semente), p1 = Forma(centro, t[1], raio, achata, semente), p2 = Forma(centro, t[2], raio, achata, semente);
                    Tri(c, p0, p1, p2, centro);
                }
            }
        }
        static Vector3 Forma(Vector3 centro, Vector3 dir, float raio, float achata, int semente)
        {
            float j = 1f + .12f * (Mathf.Sin(dir.x * 12.9898f + dir.y * 78.233f + dir.z * 37.719f + semente) * .5f);
            return centro + new Vector3(dir.x, dir.y * achata, dir.z) * raio * j;
        }
    }

    // ---------------------------------------------------------------- terreno
    static Color Tom(Color c, int h) { float f = h % 3 == 0 ? .94f : h % 3 == 1 ? 1f : 1.06f; return new Color(Mathf.Clamp01(c.r * f), Mathf.Clamp01(c.g * f), Mathf.Clamp01(c.b * f)); }
    static int Hash(int x, int z) { unchecked { uint h = (uint)(x * 73856093) ^ (uint)(z * 19349663); h ^= h >> 13; h *= 1274126177u; return (int)(h >> 3); } }

    void Construir(WorldResult r)
    {
        int S = r.Size; float u = alturaPorBloco; var B = new Construtor();
        Color terra = new Color(.45f, .30f, .20f), areia = new Color(.90f, .82f, .56f), grama = new Color(.36f, .62f, .24f),
              gramaAlta = new Color(.30f, .55f, .22f), pedra = new Color(.55f, .55f, .58f), neve = new Color(.96f, .98f, 1f), agua = new Color(.18f, .46f, .80f),
              tronco = new Color(.40f, .27f, .16f), folha = new Color(.20f, .50f, .20f), pinho = new Color(.13f, .40f, .24f);

        // altura de cada casa (o fundo do lago fica mais baixo que a água)
        System.Func<int, float> alt = i => { var t = Tiles.All[r.Cells[i]]; return (t.Kind == Kind.Water ? 1f : t.H) * u; };
        // altura de cada canto = média das casas vizinhas, para as colinas ficarem suaves
        var canto = new float[(S + 1) * (S + 1)];
        for (int z = 0; z <= S; z++)
            for (int x = 0; x <= S; x++)
            {
                float s = 0; int n = 0;
                for (int dz = -1; dz <= 0; dz++) for (int dx = -1; dx <= 0; dx++)
                { int cx = x + dx, cz = z + dz; if (cx >= 0 && cz >= 0 && cx < S && cz < S) { s += alt(cz * S + cx); n++; } }
                canto[z * (S + 1) + x] = s / n;
            }
        float meio = S / 2f;
        System.Func<int, int, Vector3> P = (px, pz) => new Vector3(px - meio, canto[pz * (S + 1) + px], pz - meio);

        for (int z = 0; z < S; z++)
            for (int x = 0; x < S; x++)
            {
                int i = z * S + x; var t = Tiles.All[r.Cells[i]]; int h = Hash(x, z);
                Color c;
                switch (t.Kind)
                {
                    case Kind.Water: c = Tom(areia * .85f, h); break;
                    case Kind.Sand: c = Tom(areia, h); break;
                    case Kind.Stone: c = Tom(pedra, h); break;
                    case Kind.Snow: c = Tom(neve, h); break;
                    default: c = Tom(t.H >= 3 ? gramaAlta : grama, h); break;
                }
                Vector3 a = P(x, z), b = P(x + 1, z), d = P(x + 1, z + 1), e = P(x, z + 1);
                if (((x + z) & 1) == 0) { B.Cima(c, a, e, d); B.Cima(Tom(c, h + 1), a, d, b); }
                else { B.Cima(c, a, e, b); B.Cima(Tom(c, h + 1), b, e, d); }

                Vector3 centro = (a + b + d + e) / 4f;
                if (t.Kind == Kind.Tree)
                {
                    float giro = (h % 100) / 100f * 6.28f, escala = .85f + (h % 7) * .05f;
                    float dx = ((h >> 4) % 9 - 4) * .04f, dz = ((h >> 8) % 9 - 4) * .04f;
                    Vector3 p = centro + new Vector3(dx, 0, dz);
                    if (t.H <= 2)
                    {   // árvore redonda
                        B.Cilindro(tronco, p, .09f * escala, .55f * escala, 6);
                        B.Bola(folha, p + Vector3.up * .95f * escala, .42f * escala, .85f, h);
                        B.Bola(Tom(folha, h + 1), p + Vector3.up * 1.25f * escala + new Vector3(.12f, 0, -.08f), .28f * escala, .9f, h + 3);
                    }
                    else
                    {   // pinheiro
                        B.Cilindro(tronco, p, .08f * escala, .35f * escala, 6);
                        B.Cone(pinho, p + Vector3.up * .3f * escala, .42f * escala, .75f * escala, 7, giro);
                        B.Cone(Tom(pinho, h + 1), p + Vector3.up * .7f * escala, .32f * escala, .7f * escala, 7, giro + .4f);
                        B.Cone(Tom(pinho, h + 2), p + Vector3.up * 1.05f * escala, .22f * escala, .6f * escala, 7, giro + .8f);
                    }
                }
                else if (t.Kind == Kind.Flower)
                {
                    Color[] fc = { new Color(.90f, .25f, .25f), new Color(.98f, .85f, .20f), Color.white, new Color(.60f, .30f, .75f) };
                    for (int k = 0; k < 4; k++)
                    {
                        int hk = Hash(x * 7 + k, z * 11 + k * 3);
                        Vector3 p = centro + new Vector3(((hk % 13) - 6) * .06f, 0.04f, (((hk >> 5) % 13) - 6) * .06f);
                        B.Bola(fc[(hk >> 2) % 4], p, .07f, .9f, hk);
                    }
                }
                else if (t.Kind == Kind.Stone && h % 3 == 0)
                {   // pedregulho
                    B.Bola(Tom(pedra * .9f, h), centro + new Vector3(((h >> 3) % 5 - 2) * .08f, .1f, ((h >> 6) % 5 - 2) * .08f), .24f, .7f, h);
                }
            }

        // lateral da ilha (terra) para o mundo parecer uma peça de diorama
        float fundo = -1.2f; Vector3 baixoCentro = new Vector3(0, fundo, 0);
        Color tl = terra;
        for (int x = 0; x < S; x++)
        {
            Vector3 a = P(x, 0), b = P(x + 1, 0), a2 = new Vector3(a.x, fundo, a.z), b2 = new Vector3(b.x, fundo, b.z);
            B.Tri(Tom(tl, x), a, b, b2, baixoCentro); B.Tri(Tom(tl, x), a, b2, a2, baixoCentro);
            a = P(x, S); b = P(x + 1, S); a2 = new Vector3(a.x, fundo, a.z); b2 = new Vector3(b.x, fundo, b.z);
            B.Tri(Tom(tl, x + 1), a, b, b2, baixoCentro); B.Tri(Tom(tl, x + 1), a, b2, a2, baixoCentro);
        }
        for (int z = 0; z < S; z++)
        {
            Vector3 a = P(0, z), b = P(0, z + 1), a2 = new Vector3(a.x, fundo, a.z), b2 = new Vector3(b.x, fundo, b.z);
            B.Tri(Tom(tl, z), a, b, b2, baixoCentro); B.Tri(Tom(tl, z), a, b2, a2, baixoCentro);
            a = P(S, z); b = P(S, z + 1); a2 = new Vector3(a.x, fundo, a.z); b2 = new Vector3(b.x, fundo, b.z);
            B.Tri(Tom(tl, z + 1), a, b, b2, baixoCentro); B.Tri(Tom(tl, z + 1), a, b2, a2, baixoCentro);
        }
        // base
        B.Tri(terra * .8f, new Vector3(-meio, fundo, -meio), new Vector3(meio, fundo, -meio), new Vector3(meio, fundo, meio), Vector3.up * 10);
        B.Tri(terra * .8f, new Vector3(-meio, fundo, -meio), new Vector3(meio, fundo, meio), new Vector3(-meio, fundo, meio), Vector3.up * 10);

        // água: um plano por casa de água, ligeiramente abaixo da areia
        float nivel = 1.8f * u;
        for (int z = 0; z < S; z++)
            for (int x = 0; x < S; x++)
                if (Tiles.All[r.Cells[z * S + x]].Kind == Kind.Water)
                {
                    float x0 = x - meio, z0 = z - meio;
                    Color ca = Tom(agua, Hash(x, z));
                    B.Cima(ca, new Vector3(x0, nivel, z0), new Vector3(x0, nivel, z0 + 1), new Vector3(x0 + 1, nivel, z0 + 1));
                    B.Cima(ca, new Vector3(x0, nivel, z0), new Vector3(x0 + 1, nivel, z0 + 1), new Vector3(x0 + 1, nivel, z0));
                }

        // marcas das casas que quebram regras (só na ordem fixa)
        foreach (int i in r.Conflicts)
        {
            int x = i % S, z = i / S; Vector3 p = P(x, z); p = new Vector3(x - meio + .5f, alt(i) + .02f, z - meio + .5f);
            B.Cone(new Color(.95f, .1f, .1f), p, .2f, .9f, 4, 0.78f);
        }

        // vira GameObjects, um por cor
        foreach (var kv in B.malhas)
        {
            var go = new GameObject("Malha"); go.transform.SetParent(transform, false);
            var mesh = new Mesh(); mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(kv.Value.v); mesh.SetTriangles(kv.Value.t, 0); mesh.RecalculateNormals(); mesh.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            go.AddComponent<MeshRenderer>().sharedMaterial = PegaMaterial(kv.Value.cor);
            partes.Add(go);
        }
    }

    Material PegaMaterial(Color c)
    {
        Color32 k = c; int chave = k.r | (k.g << 8) | (k.b << 16);
        Material m; if (materiais.TryGetValue(chave, out m) && m != null) return m;
        Shader s = null;
        foreach (var n in new[] { "Universal Render Pipeline/Lit", "Standard", "HDRP/Lit", "Legacy Shaders/Diffuse", "Diffuse", "Sprites/Default" })
        { s = Shader.Find(n); if (s != null) break; }
        m = new Material(s); m.color = c;
        if (m.HasProperty("_Glossiness")) m.SetFloat("_Glossiness", 0f);
        if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0f);
        if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", 0f);
        materiais[chave] = m; return m;
    }

    // ---------------------------------------------------------------- câmera orbital
    void Update()
    {
        if (cam == null) { cam = Camera.main; if (cam == null) return; }
        float escala = Mathf.Max(1f, Screen.height / 720f);
        bool sobrePainel = painelAberto && Input.mousePosition.x < 330f * escala;
        if (Input.GetMouseButton(0) && !sobrePainel)
        {
            th += Input.GetAxis("Mouse X") * .06f; ph = Mathf.Clamp(ph - Input.GetAxis("Mouse Y") * .06f, .15f, 1.5f); girarSozinho = false;
        }
        if (!sobrePainel) dist = Mathf.Clamp(dist * (1f - Input.GetAxis("Mouse ScrollWheel") * .6f), 8f, 140f);
        if (girarSozinho) th += Time.deltaTime * .25f;
        cam.transform.position = new Vector3(dist * Mathf.Sin(ph) * Mathf.Cos(th), dist * Mathf.Cos(ph), dist * Mathf.Sin(ph) * Mathf.Sin(th)) + Vector3.up * 2f;
        cam.transform.LookAt(Vector3.up * 2f);
    }

    // ---------------------------------------------------------------- menu (IMGUI, funciona em qualquer pipeline)
    void OnGUI()
    {
        float s = Mathf.Max(1f, Screen.height / 720f);
        GUI.matrix = Matrix4x4.Scale(new Vector3(s, s, 1));
        if (GUI.Button(new Rect(10, 10, 100, 34), painelAberto ? "Fechar" : "Opções")) painelAberto = !painelAberto;
        GUI.Label(new Rect(Screen.width / s - 460, 12, 450, 28), status);
        if (!painelAberto) return;

        GUILayout.BeginArea(new Rect(0, 52, 330, Screen.height / s - 52), GUI.skin.box);
        rolagem = GUILayout.BeginScrollView(rolagem);
        GUILayout.Label("PAISAGEM");
        int p = GUILayout.SelectionGrid((int)paisagem, nomesPaisagem, 3);
        GUILayout.Space(6); GUILayout.Label("MÉTODO");
        int m = GUILayout.SelectionGrid((int)metodo, nomesMetodo, 1);
        GUILayout.Label(metodo == Method.Classic
            ? "Escolhe a casa com menos opções, colapsa e propaga as regras. Sai sempre válido."
            : "Preenche casa por casa olhando só os vizinhos já feitos, como o circuito quântico ideal. Pode quebrar regras.");
        GUILayout.Space(6); GUILayout.Label("TAMANHO: " + tamanho + "x" + tamanho);
        int tam = Mathf.RoundToInt(GUILayout.HorizontalSlider(tamanho, 12, 40) / 2f) * 2;
        GUILayout.Space(6); GUILayout.Label("SEMENTE");
        textoSemente = GUILayout.TextField(textoSemente, 9);
        bool novo = GUILayout.Button("Novo mundo");
        GUILayout.Space(6);
        girarSozinho = GUILayout.Toggle(girarSozinho, "Girar sozinho");
        if (GUILayout.Button("Reiniciar câmera")) { th = .8f; ph = .95f; dist = tamanho * 1.35f + 4f; }
        GUILayout.Space(6); GUILayout.Label("MEDIR");
        if (GUILayout.Button("Medir 100 mundos")) Medir();
        GUILayout.Label(resultadoMedida);
        GUILayout.EndScrollView();
        GUILayout.EndArea();

        int sem; int.TryParse(textoSemente, out sem);
        bool mudou = p != (int)paisagem || m != (int)metodo || tam != tamanho || sem != semente;
        if (novo) { sem = Random.Range(0, 100000); textoSemente = sem.ToString(); mudou = true; }
        if (mudou)
        {
            if (tam != tamanho) dist = tam * 1.35f + 4f;
            paisagem = (Preset)p; metodo = (Method)m; tamanho = tam; semente = sem; Gerar();
        }
    }

    void Medir()
    {
        int ok = 0, reinicios = 0; var t0 = System.Diagnostics.Stopwatch.StartNew();
        for (int s = 1; s <= 100; s++) { var r = Wfc.Generate(paisagem, metodo, tamanho, s); if (r.Valid) ok++; reinicios += r.Restarts; }
        resultadoMedida = ok + "% válidos · " + (t0.Elapsed.TotalMilliseconds / 100).ToString("0.0") + " ms por mundo · " + (reinicios / 100f).ToString("0.00") + " reinícios";
    }
}

// Cria o mundo, a câmera e a luz sozinho quando você aperta Play numa cena que não tem um WfcWorld.
public static class WfcBootstrap
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Boot()
    {
#if UNITY_2023_1_OR_NEWER
        if (Object.FindFirstObjectByType<WfcWorld>() != null) return;
#else
        if (Object.FindObjectOfType<WfcWorld>() != null) return;
#endif
        if (Camera.main == null)
        {
            var c = new GameObject("Main Camera"); c.tag = "MainCamera"; var cam = c.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(.56f, .77f, 1f); cam.nearClipPlane = .1f; cam.farClipPlane = 500f;
        }
        else { Camera.main.clearFlags = CameraClearFlags.SolidColor; Camera.main.backgroundColor = new Color(.56f, .77f, 1f); }
        var luzes = Object.FindObjectsOfType<Light>();
        if (luzes.Length == 0)
        {
            var l = new GameObject("Luz do sol"); var luz = l.AddComponent<Light>(); luz.type = LightType.Directional; luz.intensity = 1.1f;
            l.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        }
        RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat; RenderSettings.ambientLight = new Color(.55f, .6f, .7f);
        new GameObject("WFC Mundo").AddComponent<WfcWorld>();
    }
}
