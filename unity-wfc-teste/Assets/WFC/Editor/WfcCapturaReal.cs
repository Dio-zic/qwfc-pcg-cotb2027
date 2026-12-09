// Capturas reais da Game view: abre o editor com -executeMethod WfcCapturaReal.Iniciar (ou menu WFC > Capturar previews reais),
// entra no Play, gera cada paisagem/método e salva a Game view inteira (ScreenCapture) em <projeto>/Previews_reais/.
// No fim sai do Play e deixa o editor aberto. Erros e avisos do Console vão para Previews_reais/console.txt.
#if UNITY_EDITOR
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using PcgWfc;

[InitializeOnLoad]
public static class WfcCapturaReal
{
    const string Flag = "WfcCapturaReal.ativo";
    struct Job { public Preset p; public Method m; public int s, seed; }
    static List<Job> jobs; static int idx, espera; static string arquivo; static float desde; static string dir;
    static readonly List<string> console = new List<string>();

    static WfcCapturaReal() { EditorApplication.playModeStateChanged += Mudou; }

    [MenuItem("WFC/Capturar previews reais")]
    public static void Iniciar()
    {
        if (EditorApplication.isPlaying) return;
        EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
        EditorApplication.ExecuteMenuItem("Window/General/Game");
        SessionState.SetBool(Flag, true);
        EditorApplication.isPlaying = true;
    }

    static void Mudou(PlayModeStateChange s)
    {
        if (s != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Flag, false)) return;
        SessionState.SetBool(Flag, false);
        dir = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Previews_reais")); Directory.CreateDirectory(dir);
        console.Clear(); Application.logMessageReceived += Log;
        jobs = new List<Job>();
        foreach (Preset p in System.Enum.GetValues(typeof(Preset)))
            foreach (Method m in System.Enum.GetValues(typeof(Method))) jobs.Add(new Job { p = p, m = m, s = 26, seed = 1 });
        foreach (var p in new[] { Preset.Ilha, Preset.Montanha })
            foreach (int tam in new[] { 12, 40 })
                foreach (Method m in System.Enum.GetValues(typeof(Method))) jobs.Add(new Job { p = p, m = m, s = tam, seed = 1 });
        idx = -1; espera = 0; arquivo = null; desde = 0;
        EditorApplication.update += Passo;
    }

    static void Log(string msg, string pilha, LogType t)
    {
        if (t != LogType.Log) console.Add(t + ": " + msg + (string.IsNullOrEmpty(pilha) ? "" : "\n" + pilha));
    }

    static void Passo()
    {
        if (!EditorApplication.isPlaying) { EditorApplication.update -= Passo; return; }
        var w = Object.FindAnyObjectByType<WfcWorld>(); if (w == null) return;
        if (arquivo != null)
        {   // esperando o arquivo da captura anterior aparecer
            if (!File.Exists(arquivo) && Time.realtimeSinceStartup - desde < 10f) return;
            arquivo = null;
        }
        if (espera > 0) { espera--; if (espera == 0) Capturar(); return; }
        idx++;
        if (idx >= jobs.Count)
        {
            EditorApplication.update -= Passo; Application.logMessageReceived -= Log;
            File.WriteAllText(Path.Combine(dir, "console.txt"), console.Count == 0 ? "Sem erros ou avisos no Console durante as capturas.\n" : string.Join("\n\n", console));
            Debug.Log("[Captura] fim: " + jobs.Count + " imagens em " + dir);
            EditorApplication.isPlaying = false;
            return;
        }
        var j = jobs[idx];
        w.paisagem = j.p; w.metodo = j.m; w.tamanho = j.s; w.semente = j.seed; w.girarSozinho = false;
        var f = BindingFlags.NonPublic | BindingFlags.Instance; var tp = typeof(WfcWorld);
        tp.GetField("th", f).SetValue(w, .8f); tp.GetField("ph", f).SetValue(w, .95f);
        tp.GetField("dist", f).SetValue(w, j.s * 1.35f + 4f); tp.GetField("painelAberto", f).SetValue(w, false);
        tp.GetField("textoSemente", f).SetValue(w, j.seed.ToString());
        w.Gerar();
        espera = 30; // alguns quadros para a malha e o rótulo aparecerem
    }

    static void Capturar()
    {
        var j = jobs[idx]; var w = Object.FindAnyObjectByType<WfcWorld>();
        string status = (string)typeof(WfcWorld).GetField("status", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(w);
        arquivo = Path.Combine(dir, string.Format("{0}_{1}_{2}x{2}_semente{3}.png", j.p, j.m, j.s, j.seed));
        if (File.Exists(arquivo)) File.Move(arquivo, arquivo + "." + System.DateTime.Now.ToString("yyyyMMddHHmmss") + ".bak");
        ScreenCapture.CaptureScreenshot(arquivo);
        desde = Time.realtimeSinceStartup;
        Debug.Log("[Captura] " + Path.GetFileName(arquivo) + " | " + status);
    }
}
#endif
