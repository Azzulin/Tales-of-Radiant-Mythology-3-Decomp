// Exporta a lista de funções do programa: vaddr, tamanho do corpo, distância até a próxima função
// e nome. Só leitura. Uso headless:
//   analyzeHeadless <proj> RM3 -process EBOOT.elf -noanalysis -readOnly -scriptPath ghidra/scripts
//       -postScript Rm3ExportFunctions.java <saida.csv>
//@category RM3
import java.io.*;
import java.util.*;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;

public class Rm3ExportFunctions extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		File saida = args.length > 0 ? new File(args[0]) : askFile("CSV de saida", "Salvar");
		List<Function> fs = new ArrayList<>();
		for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
			fs.add(f);
		}
		try (PrintWriter w = new PrintWriter(saida, "UTF-8")) {
			w.println("vaddr,tamanho_corpo,ate_proxima,nome");
			for (int i = 0; i < fs.size(); i++) {
				Function f = fs.get(i);
				long ini = f.getEntryPoint().getOffset();
				long corpo = f.getBody().getNumAddresses();
				long ateProx = i + 1 < fs.size()
						? fs.get(i + 1).getEntryPoint().getOffset() - ini : corpo;
				w.println(String.format("0x%08X,%d,%d,%s", ini, corpo, ateProx, f.getName()));
			}
		}
		println("funcoes exportadas: " + fs.size() + " -> " + saida);
	}
}
