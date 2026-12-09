using System; using System.Linq; using System.Diagnostics; using PcgWfc;
class B { static void Main() { System.Threading.Thread.CurrentThread.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
  Console.WriteLine("paisagem,metodo,tamanho,mundos,validos_pct,achou_pct,media_casas_conflito,media_reinicios,ms_por_mundo,determinismo");
  foreach (Preset p in Enum.GetValues(typeof(Preset))) foreach (Method m in Enum.GetValues(typeof(Method))) foreach (int s in new[]{12,26,40}) {
    int ok=0, found=0; long conf=0, rest=0; var sw=Stopwatch.StartNew();
    for (int seed=1; seed<=100; seed++){ var r=Wfc.Generate(p,m,s,seed); if(r.Valid)ok++; if(r.Found)found++; conf+=r.Conflicts.Count; rest+=r.Restarts; }
    double ms=sw.Elapsed.TotalMilliseconds/100;
    var a=Wfc.Generate(p,m,s,42); var b=Wfc.Generate(p,m,s,42); bool det = a.Cells!=null && b.Cells!=null && a.Cells.SequenceEqual(b.Cells);
    Console.WriteLine($"{p},{m},{s},100,{ok},{found},{conf/100.0:0.0},{rest/100.0:0.00},{ms:0.00},{(det?"sim":"nao")}");
  } } }
