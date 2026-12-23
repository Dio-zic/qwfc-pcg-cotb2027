// Verificação C# x Python da ordem fixa (QWFC ideal). Compilar: mcs Harness.cs ../Assets/WFC/WfcCore.cs -out:h.exe
// Usa a ordem fixa REAL do Unity (Wfc.Fixed, por reflexão) com pesos e domínios reais, S=3, e imprime
// Allow, domínios, pesos e 200000 amostras (uma por semente do Rng).
using System; using System.Reflection; using System.Text; using PcgWfc; 
class H {
  static void Main(string[] a) {
    int S = 3, N = Tiles.N; int seed = 7; var preset = (Preset)Enum.Parse(typeof(Preset), a.Length > 0 ? a[0] : "Vale");
    var w = Wfc.CellWeights(preset, S, seed); var d = Wfc.Domains(preset, S);
    var fx = typeof(Wfc).GetMethod("Fixed", BindingFlags.NonPublic | BindingFlags.Static);
    var sb = new StringBuilder();
    sb.AppendLine("ALLOW " + string.Join(" ", Tiles.Allow));
    sb.AppendLine("DOM " + string.Join(" ", d));
    var ws = new string[w.Length]; for (int i = 0; i < w.Length; i++) ws[i] = w[i].ToString("R", System.Globalization.CultureInfo.InvariantCulture);
    sb.AppendLine("W " + string.Join(" ", ws));
    for (int s = 0; s < 200000; s++) {
      var r = (WorldResult)fx.Invoke(null, new object[] { S, w, d, new Rng(s * 7919 + 13) });
      sb.AppendLine("S " + string.Join(",", r.Cells));
    }
    Console.Write(sb.ToString());
  }
}
