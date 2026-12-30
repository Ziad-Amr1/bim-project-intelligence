import { Box } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function LoginPage() {
  return (
    <div className="flex min-h-[70vh] items-center justify-center">
      <Card className="w-full max-w-md">
        <CardHeader>
          <div className="mb-2 flex size-10 items-center justify-center rounded-lg bg-primary-muted text-primary">
            <Box className="size-5" aria-hidden="true" />
          </div>
          <CardTitle className="font-editorial text-2xl font-medium">REKA Workspace Access</CardTitle>
          <CardDescription>
            Authentication is not enabled in this local development build. Open the workspace directly.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild className="w-full">
            <Link href="/">Continue to Project Overview</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
