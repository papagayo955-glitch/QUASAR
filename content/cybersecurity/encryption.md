---
title: Encryption
kind: concept
dates: public-key 1976
sort: 1976
summary: Scrambling information so that only those with the right key can read it, and the argument over who should hold keys.
see: information-theory: its theoretical base; internet: trade online depends on it; surveillance: what it resists; liberty: privacy against security
added: 2026-12-31
---

For most of history both sides needed the same secret key, which first had to be delivered safely. In 1976 Whitfield Diffie and Martin Hellman published a way around this, in which part of the key can be public [@diffie]. In 1978 Ronald Rivest, Adi Shamir and Leonard Adleman presented a practical system, now called RSA. It relies on the difficulty of finding the prime factors of very large numbers [@rsa]. British government researchers had found similar methods earlier but kept them secret.

## What it does
Each person has a public key and a private one. Anyone can lock a message with the public key, and only the private key opens it. Used the other way round, it produces a signature that proves who sent something. Every secure website relies on this.

## The policy dispute
In end-to-end encryption the company carrying a message cannot read it. Police say this hides crime, including the abuse of children. Security experts reply that a door for the police is also a door for criminals and hostile states, and that no way is known to build one that only good people can use.

## Quantum computers
A large enough quantum computer could break RSA. None exists yet. New methods designed to resist it were standardised in the United States in 2024 and are being introduced, partly because messages recorded today could be read later.

Most real break-ins do not defeat the mathematics. They steal passwords, trick people or use faulty software.
