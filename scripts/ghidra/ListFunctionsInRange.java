import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;

// Lists functions in an address range and the gaps without any defined instruction. Args: start end
public class ListFunctionsInRange extends GhidraScript {
  public void run() throws Exception {
    Address start = toAddr(getScriptArgs()[0]), end = toAddr(getScriptArgs()[1]);
    Listing l = currentProgram.getListing();
    for (Function f : l.getFunctions(new AddressSet(start, end), true))
      println("FN " + f.getEntryPoint() + " " + f.getName() + " size=" + f.getBody().getNumAddresses());
    Address a = start;
    Address gapStart = null;
    while (a.compareTo(end) <= 0) {
      boolean defined = l.getInstructionContaining(a) != null;
      if (!defined && gapStart == null) gapStart = a;
      if (defined && gapStart != null) { println("GAP " + gapStart + " - " + a.subtract(1)); gapStart = null; }
      a = a.add(2);
    }
    if (gapStart != null) println("GAP " + gapStart + " - " + end);
  }
}
