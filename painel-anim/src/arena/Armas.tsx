// Os modelos são as armas (Felipe, 30/12/2026). O desenho é o do coliseu da página do Prometeu (mito/prometeu),
// para a Arena ter a mesma cara: gladiadores, golens, a águia e as armas de lá.
import React from "react";
import { random } from "remotion";
import { NaMao } from "../mito/prometeu/Lutadores";
import { armaDe } from "../mito/prometeu/dados";

export const matiz = (m: string) => Math.floor(random(m.split(":")[0]) * 360);

/** A arma deitada, apontando para a direita, com o punho na origem. */
export const Arma: React.FC<{ nome: string; cinza?: boolean }> = ({ nome, cinza }) => (
  <g transform="rotate(90)" opacity={cinza ? 0.6 : 1} style={cinza ? { filter: "grayscale(1)" } : undefined}><NaMao a={armaDe(nome)} f={0} puxa={0} /></g>
);
