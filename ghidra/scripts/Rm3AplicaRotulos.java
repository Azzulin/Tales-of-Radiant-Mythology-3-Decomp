// Aplica um CSV de rótulos (vaddr,nome,tipo,tamanho,fonte) gerado por ferramentas/rotulos_eboot.py.
// Cria função onde falta, dá nome, e confere a fronteira do Ghidra contra a das FDE do .eh_frame.
// Nomes provisórios (alfa_*, prx_*, libc_XXXXXXXX, FUN_*) entram como ANALYSIS, para que um nome
// dado à mão depois (USER_DEFINED) tenha precedência; nomes oficiais entram como IMPORTED.
// Uso headless:
//   analyzeHeadless <proj> RM3 -process EBOOT.elf -noanalysis -scriptPath ghidra/scripts
//       -postScript Rm3AplicaRotulos.java <caminho do eboot.csv>
//@category RM3
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.script.GhidraScript;
import ghidra.app.util.NamespaceUtils;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;

public class Rm3AplicaRotulos extends GhidraScript {

	@Override
	public void run() throws Exception {
		String[] args = getScriptArgs();
		File csv = args.length > 0 ? new File(args[0]) : askFile("CSV de rotulos", "Abrir");
		// 2º argumento opcional: grava a lista das fronteiras FDE x Ghidra que divergiram
		PrintWriter divergencias = args.length > 1 ? new PrintWriter(args[1], "UTF-8") : null;
		if (divergencias != null) {
			divergencias.println("vaddr,tamanho_fde,tamanho_ghidra");
		}

		int criadas = 0, nomeadas = 0, rotulos = 0, falhas = 0;
		int fdeIguais = 0, fdeDiferentes = 0, corrigidas = 0, removidas = 0;
		List<String> exemplosDiferentes = new ArrayList<>();

		try (BufferedReader r = new BufferedReader(
			new InputStreamReader(new FileInputStream(csv), StandardCharsets.UTF_8))) {
			r.readLine(); // cabeçalho
			String linha;
			while ((linha = r.readLine()) != null) {
				String[] c = linha.split(",", -1);
				Address a = toAddr(Long.decode(c[0]));
				String nome = c[1], tipo = c[2], fonte = c[4];
				long tam = Long.parseLong(c[3]);
				boolean provisorio = nome.startsWith("FUN_") || nome.startsWith("alfa_") ||
					nome.startsWith("prx_") || nome.matches("libc_[0-9A-F]{8}");
				SourceType src = fonte.equals("manual") ? SourceType.USER_DEFINED
						: provisorio ? SourceType.ANALYSIS : SourceType.IMPORTED;

				if (tipo.equals("dado")) {
					createLabel(a, nome, true, src);
					rotulos++;
					continue;
				}
				Function f = getFunctionAt(a);
				if (f == null) {
					if (getInstructionAt(a) == null) {
						disassemble(a);
					}
					CreateFunctionCmd cmd = new CreateFunctionCmd(a);
					if (!cmd.applyTo(currentProgram, monitor)) {
						falhas++;
						continue;
					}
					f = getFunctionAt(a);
					criadas++;
				}
				// tamanho exato: FDE do .eh_frame, ou função casada byte a byte com uma biblioteca
				boolean exato = fonte.equals("eh_frame") || fonte.startsWith("casado_") ||
					fonte.equals("libc_sha1_casado");
				if (exato && tam > 0) {
					long corpo = f.getBody().getNumAddresses();
					Address fim = a.add(tam - 1);
					if (corpo == tam && f.getBody().getMaxAddress().equals(fim)) {
						fdeIguais++;
					}
					else {
						// A FDE é a fronteira que o compilador escreveu. O Ghidra costuma parar
						// antes dos landing pads de exceção (só alcançáveis pela LSDA). Corrige:
						// apaga função que o Ghidra começou no meio do intervalo e fixa o corpo.
						fdeDiferentes++;
						if (divergencias != null) {
							divergencias.println(a + "," + tam + "," + corpo);
						}
						if (exemplosDiferentes.size() < 10) {
							exemplosDiferentes.add(a + " FDE=" + tam + " ghidra=" + corpo);
						}
						AddressSet intervalo = new AddressSet(a, fim);
						List<Function> falsas = new ArrayList<>();
						for (Function g : currentProgram.getFunctionManager()
								.getFunctions(intervalo, true)) {
							if (!g.getEntryPoint().equals(a)) {
								falsas.add(g);
							}
						}
						for (Function g : falsas) {
							removeFunction(g);
							removidas++;
						}
						disassemble(a);
						f.setBody(intervalo);
						corrigidas++;
					}
				}
				if (!nome.startsWith("FUN_")) {
					SourceType atual = f.getSymbol().getSource();
					if (atual != SourceType.USER_DEFINED || src == SourceType.USER_DEFINED) {
						// "Classe::metodo" vira o namespace Classe + o nome metodo
						int k = nome.lastIndexOf("::");
						if (k > 0) {
							Namespace ns = NamespaceUtils.createNamespaceHierarchy(
								nome.substring(0, k), null, currentProgram, src);
							f.setParentNamespace(ns);
							nome = nome.substring(k + 2);
						}
						f.setName(nome, src);
						nomeadas++;
					}
				}
			}
		}
		if (divergencias != null) {
			divergencias.close();
		}
		println(String.format("funcoes criadas: %d; nomeadas: %d; rotulos de dado: %d; falhas: %d",
			criadas, nomeadas, rotulos, falhas));
		println(String.format("fronteira exata (FDE/casamento) x Ghidra: %d iguais, %d diferentes " +
			"(%d corpos corrigidos, %d funcoes falsas removidas)",
			fdeIguais, fdeDiferentes, corrigidas, removidas));
		for (String e : exemplosDiferentes) {
			println("  " + e);
		}
	}
}
