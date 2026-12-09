// Menu do editor: WFC > Criar mundo na cena. Adiciona um WfcWorld à cena aberta para você mexer nos
// parâmetros pelo Inspector (clique direito no componente e escolha "Gerar agora" para ver sem apertar Play).
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public static class WfcMenu
{
    [MenuItem("WFC/Criar mundo na cena")]
    static void Criar()
    {
        var go = new GameObject("WFC Mundo");
        go.AddComponent<WfcWorld>();
        Undo.RegisterCreatedObjectUndo(go, "Criar WFC Mundo");
        Selection.activeGameObject = go;
    }
}
#endif
