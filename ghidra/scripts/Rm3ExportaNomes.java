// Exporta os nomes de função dados à mão (SourceType.USER_DEFINED) para um CSV vaddr,nome.
// É assim que o trabalho de nomeação sai do projeto Ghidra local (que não vai para o git) e entra no
// repositório: depois rode  py -X utf8 ferramentas/nomes_manuais.py --importar <este.csv>
// Só leitura. Uso headless:
//   analyzeHeadless <proj> RM3 -process EBOOT.elf -noanalysis -readOnly -scriptPath ghidra/scripts
//       -postScript Rm3ExportaNomes.java <saida.csv>
// Na interface: Script Manager → RM3 → Rm3ExportaNomes (pede o arquivo de saída).
//@category RM3
import java.io.*;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;

public class Rm3ExportaNomes extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		File saida = args.length > 0 ? new File(args[0]) : askFile("CSV de saida", "Salvar");
		int n = 0;
		try (PrintWriter w = new PrintWriter(saida, "UTF-8")) {
			w.println("vaddr,nome");
			for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
				if (f.getSymbol().getSource() == SourceType.USER_DEFINED) {
					w.println(String.format("0x%08X,%s", f.getEntryPoint().getOffset(), f.getName(true)));
					n++;
				}
			}
		}
		println("nomes manuais exportados: " + n + " -> " + saida);
	}
}
