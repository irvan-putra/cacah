/*******************************************************************************
 * Copyright (c) 2009, 2026 Mountainminds GmbH & Co. KG and Contributors
 * This program and the accompanying materials are made available under
 * the terms of the Eclipse Public License 2.0 which is available at
 * https://www.eclipse.org/legal/epl-2.0
 *
 * SPDX-License-Identifier: EPL-2.0
 *
 *******************************************************************************/
package org.jacoco.core.internal.analysis.filter;

import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/**
 * Filters the {@code NoWhenBranchMatchedException} that the Kotlin compiler
 * generates at the end of an exhaustive {@code when} over a sealed set, when
 * that {@code when} sits inside a Compose restart group.
 *
 * <p>
 * {@link KotlinWhenFilter} already ignores this throw, but only when the
 * instruction that leads to it is a conditional jump to its label. Inside a
 * restart group the compiler emits the throw after the group's closing call and
 * control reaches it by falling through, so that filter does not match and the
 * throw is measured as missed although no call site can reach it.
 *
 * <p>
 * The pattern required here is deliberately narrow: the throw must directly
 * follow a call to {@code Composer.endReplaceGroup()}, which is what makes it
 * the generated branch and not a handwritten throw.
 */
final class KotlinComposeWhenFilter implements IFilter {

	private static final String COMPOSER = "androidx/compose/runtime/Composer";
	private static final String EXCEPTION = "kotlin/NoWhenBranchMatchedException";

	public void filter(final MethodNode methodNode,
			final IFilterContext context, final IFilterOutput output) {
		for (AbstractInsnNode i : methodNode.instructions) {
			match(i, output);
		}
	}

	private static void match(final AbstractInsnNode start,
			final IFilterOutput output) {
		if (start.getOpcode() != Opcodes.NEW) {
			return;
		}
		if (!EXCEPTION
				.equals(((org.objectweb.asm.tree.TypeInsnNode) start).desc)) {
			return;
		}
		// The generated throw: NEW, DUP, INVOKESPECIAL <init>, ATHROW
		AbstractInsnNode i = start.getNext();
		if (i == null || i.getOpcode() != Opcodes.DUP) {
			return;
		}
		i = i.getNext();
		if (i == null || i.getOpcode() != Opcodes.INVOKESPECIAL
				|| !EXCEPTION.equals(((MethodInsnNode) i).owner)) {
			return;
		}
		i = i.getNext();
		if (i == null || i.getOpcode() != Opcodes.ATHROW) {
			return;
		}
		// ... and it must directly follow the end of a Compose replace group.
		AbstractInsnNode previous = skipLabels(start.getPrevious());
		if (previous == null || previous.getOpcode() != Opcodes.INVOKEINTERFACE
				|| !COMPOSER.equals(((MethodInsnNode) previous).owner)
				|| !"endReplaceGroup"
						.equals(((MethodInsnNode) previous).name)) {
			return;
		}
		// The group the throw closes was opened for the else branch, so it is
		// skipped on every composition where a branch matches, and its open and
		// close are measured as missed with the throw. They go together.
		AbstractInsnNode from = previous;
		// endReplaceGroup takes the composer, so step over that argument first.
		final AbstractInsnNode openArg = skipLabels(previous.getPrevious());
		final AbstractInsnNode open = openArg == null ? null
				: skipLabels(openArg.getPrevious());
		if (open != null && open.getOpcode() == Opcodes.INVOKEINTERFACE
				&& COMPOSER.equals(((MethodInsnNode) open).owner)
				&& "startReplaceGroup".equals(((MethodInsnNode) open).name)) {
			// startReplaceGroup takes a group key, and the composer before it.
			final AbstractInsnNode key = skipLabels(open.getPrevious());
			final AbstractInsnNode composer = key == null ? null
					: skipLabels(key.getPrevious());
			if (key != null && key.getOpcode() == Opcodes.LDC
					&& composer != null) {
				from = composer;
			}
		}
		output.ignore(from, i);
	}

	private static AbstractInsnNode skipLabels(final AbstractInsnNode node) {
		AbstractInsnNode n = node;
		while (n != null && n.getType() == AbstractInsnNode.LABEL) {
			n = n.getPrevious();
		}
		return n;
	}
}
